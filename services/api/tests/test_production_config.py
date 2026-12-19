"""Production guards: internal key, boot, preflight (D70, D77); Brevo and Resend mail (D68)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import preflight, seed
from app.config import Settings, get_settings
from app.identity import mail
from tests.factories import make_registry

KEY = "k" * 32
PUBLIC = "/api/v1/public/registries"

GOOD = {
    "app_env": "production",
    "internal_api_key": KEY,
    "web_base_url": "https://registry.example.com",
    "mail_transport": "resend",
    "resend_api_key": "re_test",
    "mail_from": "hello@registry.example.com",
    "mail_from_name": "Registry",
    "signup_allowlist": "a@example.com, b@example.com",
    # Compose zeroes the caps for local dev; pinned so the container env can't leak in.
    "mail_per_recipient_hourly": 5,
    "mail_per_recipient_daily": 10,
    "mail_daily_cap": 90,
    "mail_per_source_hourly": 10,
    "mail_daily_member_reserve": 30,
}
BREVO = GOOD | {"mail_transport": "brevo", "resend_api_key": "", "brevo_api_key": "xkeysib-t"}


@pytest.fixture
def keyed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "internal_api_key", KEY)


def test_without_the_key_header_a_real_route_is_404(
    keyed: None, client: TestClient, session: Session
) -> None:
    registry = make_registry(session)

    assert client.get(f"{PUBLIC}/{registry.slug}").status_code == 404


def test_a_wrong_key_is_404(keyed: None, client: TestClient, session: Session) -> None:
    registry = make_registry(session)

    response = client.get(f"{PUBLIC}/{registry.slug}", headers={"X-Internal-Key": "x" * 32})

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_the_right_key_reaches_the_route(
    keyed: None, client: TestClient, session: Session
) -> None:
    registry = make_registry(session)

    response = client.get(f"{PUBLIC}/{registry.slug}", headers={"X-Internal-Key": KEY})

    assert response.status_code == 200


def test_health_needs_no_key(keyed: None, client: TestClient) -> None:
    assert client.get("/health").status_code == 200


def test_no_key_configured_means_no_gate(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, session: Session
) -> None:
    monkeypatch.setattr(get_settings(), "internal_api_key", "")
    registry = make_registry(session)

    assert client.get(f"{PUBLIC}/{registry.slug}").status_code == 200


def test_good_production_settings_have_no_problems() -> None:
    settings = Settings(**GOOD)
    assert settings.public_signup_enabled is False
    assert settings.production_problems() == []


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("signup_allowlist", " , "),
        ("mail_per_recipient_hourly", 0),
        ("mail_per_recipient_daily", -1),
        ("mail_daily_cap", 0),
        ("mail_per_source_hourly", 0),
        ("mail_daily_member_reserve", 0),
    ],
)
def test_preflight_requires_rollback_and_mail_budgets(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    enabled: bool,
    field: str,
    value: str | int,
) -> None:
    settings = Settings(**(GOOD | {"public_signup_enabled": enabled, field: value}))
    monkeypatch.setattr(preflight, "get_settings", lambda: settings)

    assert preflight.main() == 1
    assert field.upper() in capsys.readouterr().err


def test_public_signup_passes_preflight_only_with_room_for_members() -> None:
    assert Settings(**GOOD, public_signup_enabled=True).production_problems() == []
    tight = GOOD | {"mail_daily_cap": 30, "mail_daily_member_reserve": 30}
    assert Settings(**tight).production_problems() == []
    assert Settings(**tight, public_signup_enabled=True).production_problems() == [
        "MAIL_DAILY_MEMBER_RESERVE must be below MAIL_DAILY_CAP"
    ]


def test_brevo_with_a_key_and_an_allowlist_has_no_problems() -> None:
    assert Settings(**BREVO).production_problems() == []


def test_brevo_without_a_key_is_reported() -> None:
    assert Settings(**(BREVO | {"brevo_api_key": ""})).production_problems() != []


def test_local_settings_are_not_checked() -> None:
    local = Settings(**(GOOD | {"app_env": "local", "internal_api_key": ""}))

    assert local.production_problems() == []


@pytest.mark.parametrize(
    "override",
    [
        {"internal_api_key": ""},
        {"internal_api_key": "k" * 31},
        {"web_base_url": "http://registry.example.com"},
        {"mail_transport": "smtp"},
        {"resend_api_key": ""},
        {"mail_from": ""},
        {"mail_from": "hello@registry.local"},
        {"mail_from": "Registry <hello@registry.local>"},
        {"mail_from": "Registry <hello@registry.example.com>"},
        {"signup_allowlist": ""},
        {"signup_allowlist": " , "},
    ],
)
def test_bad_production_settings_are_reported(override: dict[str, str]) -> None:
    assert Settings(**(GOOD | override)).production_problems() != []


def test_preflight_fails_on_bad_production_settings(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = Settings(**(GOOD | {"signup_allowlist": ""}))
    monkeypatch.setattr(preflight, "get_settings", lambda: bad)

    assert preflight.main() == 1
    assert "SIGNUP_ALLOWLIST" in capsys.readouterr().err


def test_preflight_passes_locally(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    local = Settings(**(GOOD | {"app_env": "local", "signup_allowlist": ""}))
    monkeypatch.setattr(preflight, "get_settings", lambda: local)

    assert preflight.main() == 0
    assert capsys.readouterr().err == ""


@dataclass
class FakeResponse:
    status_code: int


MAIL_FIELDS = ("mail_transport", "resend_api_key", "brevo_api_key", "mail_from", "mail_from_name")


def _transport(monkeypatch: pytest.MonkeyPatch, values: dict[str, str]) -> None:
    settings = get_settings()
    for name in MAIL_FIELDS:
        monkeypatch.setattr(settings, name, values.get(name, ""))


@pytest.fixture
def resend(monkeypatch: pytest.MonkeyPatch) -> None:
    _transport(monkeypatch, GOOD)


@pytest.fixture
def brevo(monkeypatch: pytest.MonkeyPatch) -> None:
    _transport(monkeypatch, BREVO)


def _capture_posts(monkeypatch: pytest.MonkeyPatch, status: int) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        calls.append({"url": url, **kwargs})
        return FakeResponse(status)

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


def test_resend_posts_text_and_rtl_html(resend: None, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture_posts(monkeypatch, 200)
    link = "https://x.test/editor/session?token=t<script>"

    assert mail.send_magic_link(to="a@example.com", link=link) is True

    [call] = calls
    assert call["url"] == "https://api.resend.com/emails"
    assert call["headers"]["Authorization"] == "Bearer re_test"
    body = call["json"]
    assert body["to"] == ["a@example.com"]
    assert body["from"] == "Registry <hello@registry.example.com>"
    assert 'dir="rtl"' in body["html"]
    assert "t&lt;script&gt;" in body["html"]
    assert "<script>" not in body["html"]
    assert link in body["text"]


def test_a_resend_refusal_is_false(resend: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "post", lambda *_, **__: FakeResponse(500))

    assert mail.send_magic_link(to="a@example.com", link="https://x.test/l") is False


def _unreachable(*_: Any, **__: Any) -> FakeResponse:
    raise httpx.ConnectError("down")


def test_an_unreachable_resend_is_false(resend: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "post", _unreachable)

    assert mail.send_magic_link(to="a@example.com", link="https://x.test/l") is False


def test_brevo_posts_text_and_rtl_html(brevo: None, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _capture_posts(monkeypatch, 201)
    link = "https://x.test/editor/session?token=t<script>"

    assert mail.send_magic_link(to="a@example.com", link=link) is True

    [call] = calls
    assert call["url"] == "https://api.brevo.com/v3/smtp/email"
    assert call["headers"]["api-key"] == "xkeysib-t"
    body = call["json"]
    assert body["sender"] == {"email": "hello@registry.example.com", "name": "Registry"}
    assert body["to"] == [{"email": "a@example.com"}]
    assert 'dir="rtl"' in body["htmlContent"]
    assert "t&lt;script&gt;" in body["htmlContent"]
    assert "<script>" not in body["htmlContent"]
    assert link in body["textContent"]


def test_a_brevo_refusal_is_false(brevo: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "post", lambda *_, **__: FakeResponse(400))

    assert mail.send_magic_link(to="a@example.com", link="https://x.test/l") is False


def test_an_unreachable_brevo_is_false(brevo: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "post", _unreachable)

    assert mail.send_magic_link(to="a@example.com", link="https://x.test/l") is False


def test_invite_html_escapes_the_names(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict[str, str]] = []

    def capture(**kwargs: str) -> bool:
        sent.append(kwargs)
        return True

    monkeypatch.setattr(mail, "_deliver", capture)

    mail.send_partner_invite(to="b@example.com", link="https://x.test/i", names="<b>Noa</b>")

    [message] = sent
    assert "&lt;b&gt;Noa&lt;/b&gt;" in message["html"]
    assert "<b>" not in message["html"]


def test_seed_refuses_demo_registries_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_database() -> None:
        raise AssertionError("the guard must refuse before opening a session")

    monkeypatch.setattr(get_settings(), "app_env", "production")
    monkeypatch.setattr(seed, "SessionFactory", no_database)
    monkeypatch.setattr("sys.argv", ["app.seed"])

    with pytest.raises(SystemExit) as refused:
        seed.main()

    assert "--catalog-only" in str(refused.value)
