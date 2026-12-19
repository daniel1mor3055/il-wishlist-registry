"""Sentry error reporting. Inert unless SENTRY_DSN is set; never sends PII."""

from __future__ import annotations

import logging
import os
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from app.config import get_settings
from app.logs import safe_message

_OFF = {"mode": "off"}
_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"})
_EVENT_KEYS = (
    "event_id",
    "timestamp",
    "platform",
    "level",
    "logger",
    "environment",
    "release",
    "sdk",
)
_MECHANISM_KEYS = (
    "type",
    "handled",
    "synthetic",
    "source",
    "exception_id",
    "parent_id",
    "is_exception_group",
)
_FRAME_KEYS = (
    "filename",
    "module",
    "function",
    "lineno",
    "colno",
    "in_app",
    "pre_context",
    "context_line",
    "post_context",
)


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
        "max_breadcrumbs": 0,
        # A failed chain sync is caught and logged, not raised; no Sentry Logs, no log breadcrumbs.
        "integrations": [
            LoggingIntegration(level=None, event_level=logging.ERROR, breadcrumb_level=None)
        ],
        "before_send": scrub_event,
        # No traces_sample_rate or traces_sampler: transactions are named after URLs and routes.
    }


def init_sentry() -> bool:
    dsn = get_settings().sentry_dsn.strip()
    if not dsn:
        return False
    sentry_sdk.init(**sentry_options(dsn))
    return True


def _pick(source: Any, keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: source[key] for key in keys if key in source} if isinstance(source, dict) else {}


def _exception(value: dict[str, Any]) -> dict[str, Any]:
    safe = _pick(value, ("type", "module"))
    if mechanism := _pick(value.get("mechanism"), _MECHANISM_KEYS):
        safe["mechanism"] = mechanism
    frames = (value.get("stacktrace") or {}).get("frames") or []
    if frames:
        safe["stacktrace"] = {"frames": [_pick(frame, _FRAME_KEYS) for frame in frames]}
    return safe


def scrub_event(event: dict[str, Any], hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """Rebuilds the event from an allowlist: no URL, query, user, extra, tags or breadcrumbs."""
    safe = _pick(event, _EVENT_KEYS)
    method = (event.get("request") or {}).get("method")
    if method in _METHODS:
        safe["request"] = {"method": method}
    status = ((event.get("contexts") or {}).get("response") or {}).get("status_code")
    if type(status) is int:
        safe["contexts"] = {"response": {"status_code": status}}
    values = (event.get("exception") or {}).get("values") or []
    if values:
        safe["exception"] = {"values": [_exception(value) for value in values]}
    record = (hint or {}).get("log_record")
    if isinstance(record, logging.LogRecord):
        safe["logentry"] = {"message": safe_message(record)}
    elif not values:
        safe["logentry"] = {"message": "[redacted]"}
    return safe
