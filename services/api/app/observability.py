"""Sentry error reporting. Inert unless SENTRY_DSN is set; never sends PII."""

from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from app.config import get_settings
from app.logs import redact_pg_detail

_OFF = {"mode": "off"}
_URL_KEYS = ("url", "url.full", "http.url")
_QUERY_KEYS = ("url.query", "http.query", "url.fragment", "http.fragment")


def sentry_options(dsn: str) -> dict[str, Any]:
    return {
        "dsn": dsn,
        "environment": get_settings().app_env,
        "release": os.environ.get("RAILWAY_GIT_COMMIT_SHA") or None,
        "data_collection": {
            "user_info": False,
            "cookies": _OFF,
            "http_headers": {"request": _OFF},
            "http_bodies": [],
            "url_query_params": _OFF,
            "graphql": {"document": False, "variables": False},
            "gen_ai": {"inputs": False, "outputs": False},
            "mcp": {"inputs": False, "outputs": False},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": False,
        },
        "max_request_body_size": "never",
        "auto_session_tracking": False,
        # Logged errors become events (a failed chain sync is caught and logged, not raised);
        # no Sentry Logs and no log breadcrumbs, since messages can carry user data.
        "integrations": [
            LoggingIntegration(level=None, event_level=logging.ERROR, breadcrumb_level=None)
        ],
        "before_send": scrub_event,
        "before_breadcrumb": scrub_breadcrumb,
    }


def init_sentry() -> bool:
    dsn = get_settings().sentry_dsn.strip()
    if not dsn:
        return False
    sentry_sdk.init(**sentry_options(dsn))
    return True


def scrub_event(event: dict[str, Any], hint: dict[str, Any] | None = None) -> dict[str, Any]:
    event.pop("user", None)
    request = event.get("request")
    if isinstance(request, dict):
        kept: dict[str, Any] = {}
        if isinstance(request.get("method"), str):
            kept["method"] = request["method"]
        if isinstance(request.get("url"), str):
            kept["url"] = _without_token(request["url"])
        event["request"] = kept
    contexts = event.get("contexts")
    if isinstance(contexts, dict) and isinstance(contexts.get("response"), dict):
        status = contexts["response"].get("status_code")
        contexts["response"] = {"status_code": status} if status is not None else {}
    for exception in (event.get("exception") or {}).get("values") or []:
        if isinstance(exception.get("value"), str):
            exception["value"] = redact_pg_detail(exception["value"])
    for section in ("exception", "threads"):
        for value in (event.get(section) or {}).get("values") or []:
            for frame in (value.get("stacktrace") or {}).get("frames") or []:
                frame.pop("vars", None)
    logentry = event.get("logentry")
    if isinstance(logentry, dict):
        for key in ("message", "formatted"):
            if isinstance(logentry.get(key), str):
                logentry[key] = redact_pg_detail(logentry[key])
    breadcrumbs = event.get("breadcrumbs")
    if isinstance(breadcrumbs, dict) and isinstance(breadcrumbs.get("values"), list):
        breadcrumbs["values"] = [scrub_breadcrumb(crumb) for crumb in breadcrumbs["values"]]
    return event


def scrub_breadcrumb(
    crumb: dict[str, Any], hint: dict[str, Any] | None = None
) -> dict[str, Any]:
    data = crumb.get("data")
    if crumb.get("type") == "http" and isinstance(data, dict):
        for key in _QUERY_KEYS:
            data.pop(key, None)
        for key in _URL_KEYS:
            if isinstance(data.get(key), str):
                data[key] = urlunsplit(urlsplit(data[key])._replace(query="", fragment=""))
    return crumb


def _without_token(url: str) -> str:
    parts = urlsplit(url)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    query = [(key, value) for key, value in pairs if "token" not in key.lower()]
    return urlunsplit(parts._replace(query=urlencode(query), fragment=""))
