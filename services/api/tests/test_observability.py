"""Sentry is inert without a DSN; Sentry events and production logs carry no PII (D73, D75, D76)."""

from __future__ import annotations

import json
import logging
import re
import sys
from collections.abc import Iterator
from typing import Any

import pytest
import sentry_sdk
from sentry_sdk.envelope import Envelope
from sentry_sdk.tracing_utils import has_tracing_enabled
from sentry_sdk.transport import Transport

from app.config import get_settings
from app.logs import JsonLineFormatter, configure_logging
from app.observability import init_sentry, scrub_event, sentry_options

_IP = "203.0.113.9"
_EMAIL = "noa.sentinel@example.com"
_NAME = "Avigail Sentinelson"
_SLUG = "sentinel-slug-4471"
_TOKEN = "sentinel-token-9f2c"
_QUERY = "sentinel-query"
_URL = f"https://api.example.invalid/r/{_SLUG}?token={_TOKEN}&q={_QUERY}"


def _assert_clean(text: str) -> None:
    for sentinel in (_IP, _EMAIL, _NAME, _SLUG, _TOKEN, _QUERY):
        assert sentinel not in text


def test_without_a_dsn_sentry_is_not_initialised(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "sentry_dsn", "")

    assert init_sentry() is False
    assert sentry_sdk.get_client().is_active() is False
    assert sentry_sdk.is_initialized() is False


_FRAME = {
    "filename": "app/registry/service.py",
    "module": "app.registry.service",
    "function": "reserve",
    "lineno": 123,
    "in_app": True,
    "context_line": "    return reserve(session, item)",
}


def _event() -> dict[str, Any]:
    frame = _FRAME | {"abs_path": f"/srv/{_SLUG}/service.py", "vars": {"e": _EMAIL}}
    return {
        "level": "error",
        "message": f"{_NAME} <{_EMAIL}>",
        "logentry": {"message": "hold by %s", "params": [_NAME], "formatted": _URL},
        "server_name": _IP,
        "extra": {"guest": _NAME},
        "tags": {"slug": _SLUG},
        "transaction": f"/r/{_SLUG}",
        "transaction_info": {"source": "url"},
        "fingerprint": [_SLUG],
        "request": {
            "method": "POST",
            "url": _URL,
            "query_string": f"token={_TOKEN}&q={_QUERY}",
            "headers": {"X-Session-Token": _TOKEN, "X-Forwarded-For": _IP},
            "cookies": {"guest": _TOKEN},
            "data": {"email": _EMAIL, "name": _NAME},
            "env": {"REMOTE_ADDR": _IP},
        },
        "user": {"email": _EMAIL, "ip_address": _IP, "username": _NAME},
        "contexts": {
            "response": {"status_code": 500, "headers": {"Set-Cookie": _TOKEN}},
            "trace": {"data": {"http.url": _URL}},
            "guest": {"name": _NAME},
        },
        "threads": {"values": [{"name": _SLUG}]},
        "exception": {
            "values": [
                {
                    "type": "IntegrityError",
                    "module": "sqlalchemy.exc",
                    "value": f"duplicate key\nDETAIL: Key (email)=({_EMAIL}) exists.",
                    "mechanism": {"type": "logging", "handled": True, "data": {"url": _URL}},
                    "stacktrace": {"frames": [frame]},
                }
            ]
        },
        "breadcrumbs": {"values": [{"type": "http", "message": _URL, "data": {"url": _URL}}]},
    }


def test_d75_only_method_status_exception_type_and_frames_survive() -> None:
    """D76: Sentry events are rebuilt from an allowlist."""
    event = scrub_event(_event())

    _assert_clean(json.dumps(event))
    assert event == {
        "level": "error",
        "request": {"method": "POST"},
        "contexts": {"response": {"status_code": 500}},
        "exception": {
            "values": [
                {
                    "type": "IntegrityError",
                    "module": "sqlalchemy.exc",
                    "mechanism": {"type": "logging", "handled": True},
                    "stacktrace": {"frames": [_FRAME]},
                }
            ]
        },
    }


def test_d75_an_unknown_method_or_non_numeric_status_is_dropped() -> None:
    """D76: only a known method and a numeric status survive; a bare message is redacted."""
    event = scrub_event(
        {
            "request": {"method": _EMAIL, "url": _URL},
            "contexts": {"response": {"status_code": _SLUG}},
        }
    )

    assert "request" not in event and "contexts" not in event
    assert event["logentry"] == {"message": "[redacted]"}


def _boom() -> None:
    raise ValueError(f"duplicate key\nDETAIL: Key (email)=({_EMAIL}) exists. {_URL}")


def _record(name: str, msg: str, *args: object) -> logging.LogRecord:
    try:
        _boom()
    except ValueError:
        exc_info = sys.exc_info()
    return logging.LogRecord(name, logging.ERROR, __file__, 1, msg, args, exc_info)


def test_d75_logged_errors_keep_only_allowlisted_messages() -> None:
    """D76: a logged error keeps its message only when the template is in `_SAFE_MESSAGES`."""
    listed = _record("app.sync.runner", "catalog sync failed for %s", "shilav")
    unlisted = _record("app.registry", "hold by %s", _NAME)

    assert scrub_event(_event(), {"log_record": listed})["logentry"] == {
        "message": "catalog sync failed for shilav"
    }
    assert scrub_event({}, {"log_record": unlisted})["logentry"] == {"message": "[redacted]"}


class _Recorder(Transport):
    def __init__(self, options: dict[str, Any] | None = None) -> None:
        super().__init__(options)
        self.envelopes: list[Envelope] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        self.envelopes.append(envelope)


def test_d75_the_options_are_valid_and_the_whole_envelope_is_clean() -> None:
    """D76: no tracing; a bad option would only fail at boot once SENTRY_DSN is set."""
    options = sentry_options("https://public@sentry.example.invalid/1") | {
        "integrations": [],
        "default_integrations": False,
        "auto_enabling_integrations": False,
    }
    recorder = _Recorder()
    client = sentry_sdk.Client(**options, transport=recorder)
    assert has_tracing_enabled(client.options) is False
    try:
        client.capture_event(_event())
        client.flush(timeout=1)
    finally:
        client.close(timeout=1)

    [envelope] = recorder.envelopes
    assert [item.type for item in envelope.items] == ["event"]
    sent = envelope.get_event()
    assert sent is not None
    assert sent["request"] == {"method": "POST"}
    assert sent["exception"]["values"][0]["stacktrace"]["frames"] == [_FRAME]
    _assert_clean(envelope.serialize().decode())


def test_d73_production_lines_keep_exception_type_and_frames_not_values() -> None:
    """D76: in production an exception is its class name and frames."""
    line = JsonLineFormatter().format(_record("app.registry.service", "hold by %s", _NAME))

    _assert_clean(line)
    entry = json.loads(line)
    assert (entry["level"], entry["logger"], entry["message"], entry["exception"]) == (
        "error",
        "app.registry.service",
        "[redacted]",
        "ValueError",
    )
    assert re.fullmatch(r"[\w.]*test_observability:_boom:\d+", entry["frames"][-1])


def test_development_keeps_messages_and_still_redacts_pg_detail() -> None:
    entry = json.loads(
        JsonLineFormatter(production=False).format(_record("app", "local %s", "debug"))
    )

    assert entry["message"] == "local debug"
    assert "DETAIL: [redacted]" in entry["exception"]
    assert _EMAIL not in entry["exception"]


@pytest.fixture
def _logging_state(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    root = logging.getLogger()
    level = root.level
    monkeypatch.setattr(root, "handlers", root.handlers)
    for name in ("uvicorn", "uvicorn.access"):
        logger = logging.getLogger(name)
        monkeypatch.setattr(logger, "handlers", logger.handlers)
        monkeypatch.setattr(logger, "propagate", logger.propagate)
    yield
    root.setLevel(level)


def _emit_access_line() -> None:
    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d', _IP, "GET", f"/r/{_SLUG}?q={_QUERY}", "1.1", 200
    )


@pytest.mark.usefixtures("_logging_state")
def test_d73_production_drops_access_lines_and_logs_each_record_once(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """D76: access lines and unlisted info are dropped, unlisted warnings read `[redacted]`."""
    monkeypatch.setattr(get_settings(), "app_env", "production")
    configure_logging("info")
    configure_logging("info")

    _emit_access_line()
    logging.getLogger("httpx").info("HTTP Request: GET %s", _URL)
    logging.getLogger("uvicorn.error").info("Application startup complete.")
    logging.getLogger("app.registry.service").warning("hold by %s for %s", _NAME, _SLUG)
    logging.getLogger("app.identity.mail").warning("mail send refused: status %s", 502)

    out = capsys.readouterr().out
    _assert_clean(out)
    assert [(e["logger"], e["message"]) for e in map(json.loads, out.splitlines())] == [
        ("uvicorn.error", "Application startup complete."),
        ("app.registry.service", "[redacted]"),
        ("app.identity.mail", "mail send refused: status 502"),
    ]


@pytest.mark.usefixtures("_logging_state")
def test_d77_magic_link_suppression_lines_survive_production(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """D76, D77: docs/public-registration.md tells operators to watch these info lines."""
    monkeypatch.setattr(get_settings(), "app_env", "production")
    configure_logging("info")
    messages = [
        "magic link suppressed: not allowed",
        "magic link suppressed: no client source",
        "magic link suppressed: rate limited",
    ]

    for message in messages:
        logging.getLogger("app.identity.service").info(message)

    out = capsys.readouterr().out
    assert [(e["level"], e["message"]) for e in map(json.loads, out.splitlines())] == [
        ("info", message) for message in messages
    ]


@pytest.mark.usefixtures("_logging_state")
def test_d76_otlp_startup_warnings_survive_production(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """D76: ops/grafana/README.md sends operators to these lines when the heartbeat is missing."""
    monkeypatch.setattr(get_settings(), "app_env", "production")
    configure_logging("info")
    messages = [
        "otlp telemetry disabled: endpoint or authorization rejected",
        "otlp telemetry failed to start",
    ]

    for message in messages:
        logging.getLogger("app.telemetry").warning(message)

    out = capsys.readouterr().out
    assert [(e["level"], e["message"]) for e in map(json.loads, out.splitlines())] == [
        ("warn", message) for message in messages
    ]


@pytest.mark.usefixtures("_logging_state")
def test_d76_catalog_sync_stop_reasons_survive_production(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """D76: a failed store sync names its reason in production, not `[redacted]`."""
    monkeypatch.setattr(get_settings(), "app_env", "production")
    configure_logging("info")
    log = logging.getLogger("app.catalog.sync.run")

    log.warning("catalog sync for %s stopped: time budget exceeded", "shilav")
    log.warning("catalog sync for %s stopped: rate limited after %s products", "shilav", 12)
    log.warning("catalog sync for %s refused removals: %s of %s live rows", "shilav", 40, 120)
    log.warning("catalog sync for %s refused removals: empty product sitemap", "shilav")

    out = capsys.readouterr().out
    assert [(e["level"], e["message"]) for e in map(json.loads, out.splitlines())] == [
        ("warn", "catalog sync for shilav stopped: time budget exceeded"),
        ("warn", "catalog sync for shilav stopped: rate limited after 12 products"),
        ("warn", "catalog sync for shilav refused removals: 40 of 120 live rows"),
        ("warn", "catalog sync for shilav refused removals: empty product sitemap"),
    ]


@pytest.mark.usefixtures("_logging_state")
def test_development_keeps_access_lines_once(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(get_settings(), "app_env", "local")
    configure_logging("info")

    _emit_access_line()

    [line] = capsys.readouterr().out.splitlines()
    assert json.loads(line)["logger"] == "uvicorn.access"
    assert _SLUG in line
