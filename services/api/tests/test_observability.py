"""Sentry stays inert without a DSN, and nothing it sends carries PII."""

from __future__ import annotations

from typing import Any

import pytest
import sentry_sdk
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from app.config import get_settings
from app.observability import init_sentry, scrub_breadcrumb, scrub_event, sentry_options


def test_without_a_dsn_sentry_is_not_initialised(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "sentry_dsn", "")

    assert init_sentry() is False
    assert sentry_sdk.get_client().is_active() is False
    assert sentry_sdk.is_initialized() is False


def _event() -> dict[str, Any]:
    return {
        "request": {
            "method": "POST",
            "url": "http://api:8000/api/v1/auth/session?token=secret-token&v=2#frag",
            "query_string": "token=secret-token&v=2",
            "headers": {
                "Cookie": "guest=g-1",
                "X-Session-Token": "s-1",
                "X-Guest-Id": "g-1",
                "X-Internal-Key": "k" * 32,
                "Authorization": "Bearer b-1",
            },
            "cookies": {"guest": "g-1"},
            "data": {"email": "noa@example.com", "message": "mazal tov"},
            "env": {"REMOTE_ADDR": "203.0.113.9"},
        },
        "user": {"email": "noa@example.com", "ip_address": "203.0.113.9"},
        "contexts": {"response": {"status_code": 500, "headers": {"Set-Cookie": "x=1"}}},
        "exception": {
            "values": [
                {
                    "type": "IntegrityError",
                    "value": 'duplicate key\nDETAIL: Key (email)=(noa@example.com) exists.',
                    "stacktrace": {"frames": [{"function": "f", "vars": {"email": "noa@x"}}]},
                }
            ]
        },
        "breadcrumbs": {
            "values": [
                {
                    "type": "http",
                    "category": "httplib",
                    "data": {
                        "url": "https://api.brevo.com/v3/smtp/email?token=t&to=noa@example.com",
                        "url.query": "token=t&to=noa@example.com",
                        "http.query": "token=t",
                        "http.method": "POST",
                    },
                }
            ]
        },
    }


def test_the_scrubber_keeps_only_method_path_and_status() -> None:
    event = scrub_event(_event())

    assert event["request"] == {"method": "POST", "url": "http://api:8000/api/v1/auth/session?v=2"}
    assert "user" not in event
    assert event["contexts"]["response"] == {"status_code": 500}


def test_the_scrubber_removes_db_detail_and_frame_variables() -> None:
    [exception] = scrub_event(_event())["exception"]["values"]

    assert "noa@example.com" not in exception["value"]
    assert "DETAIL: [redacted]" in exception["value"]
    assert "vars" not in exception["stacktrace"]["frames"][0]


def test_the_scrubber_drops_http_breadcrumb_query_strings() -> None:
    [crumb] = scrub_event(_event())["breadcrumbs"]["values"]

    assert crumb["data"] == {"url": "https://api.brevo.com/v3/smtp/email", "http.method": "POST"}


def test_a_token_only_query_leaves_a_bare_path() -> None:
    event = scrub_event({"request": {"method": "GET", "url": "http://web/editor/session?token=x"}})

    assert event["request"]["url"] == "http://web/editor/session"


def test_non_http_breadcrumbs_pass_through() -> None:
    crumb = {"type": "default", "category": "query", "message": "SELECT 1"}

    assert scrub_breadcrumb(dict(crumb)) == crumb


class _Recorder(Transport):
    def __init__(self, options: dict[str, Any] | None = None) -> None:
        super().__init__(options)
        self.envelopes: list[Envelope] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        self.envelopes.append(envelope)


def test_the_options_are_valid_and_scrub_what_is_sent() -> None:
    """A bad option would only fail at boot once SENTRY_DSN is set in production."""
    options = sentry_options("https://public@sentry.example.invalid/1") | {
        "integrations": [],
        "default_integrations": False,
        "auto_enabling_integrations": False,
    }
    recorder = _Recorder()
    client = sentry_sdk.Client(**options, transport=recorder)
    try:
        client.capture_event(_event())
        client.flush(timeout=1)
    finally:
        client.close(timeout=1)

    [envelope] = recorder.envelopes
    sent = envelope.get_event()
    assert sent is not None
    assert sent["request"] == {"method": "POST", "url": "http://api:8000/api/v1/auth/session?v=2"}
    assert "noa@example.com" not in repr(sent)
    assert "secret-token" not in repr(sent)
