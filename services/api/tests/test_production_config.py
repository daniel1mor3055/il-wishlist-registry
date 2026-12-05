"""Production guards: the internal key (D70), the boot check (D70) and Resend mail (D68)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import seed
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
    "mail_from": "Registry <hello@registry.example.com>",
}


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
    assert Settings(**GOOD).production_problems() == []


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
    ],
)
def test_bad_production_settings_are_reported(override: dict[str, str]) -> None:
    assert Settings(**(GOOD | override)).production_problems() != []


@dataclass
class FakeResponse:
    status_code: int


@pytest.fixture
def resend(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "mail_transport", "resend")
    monkeypatch.setattr(settings, "resend_api_key", "re_test")
    monkeypatch.setattr(settings, "mail_from", GOOD["mail_from"])


def test_resend_posts_text_and_rtl_html(resend: None, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        calls.append({"url": url, **kwargs})
        return FakeResponse(200)

    monkeypatch.setattr(httpx, "post", fake_post)
    link = "https://x.test/editor/session?token=t<script>"

    assert mail.send_magic_link(to="a@example.com", link=link) is True

    [call] = calls
    assert call["url"] == "https://api.resend.com/emails"
    assert call["headers"]["Authorization"] == "Bearer re_test"
    body = call["json"]
    assert body["to"] == ["a@example.com"]
    assert body["from"] == GOOD["mail_from"]
    assert 'dir="rtl"' in body["html"]
    assert "t&lt;script&gt;" in body["html"]
    assert "<script>" not in body["html"]
    assert link in body["text"]


def test_a_resend_refusal_is_false(resend: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "post", lambda *_, **__: FakeResponse(500))

    assert mail.send_magic_link(to="a@example.com", link="https://x.test/l") is False


def test_an_unreachable_resend_is_false(resend: None, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: Any, **__: Any) -> FakeResponse:
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "post", refuse)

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
