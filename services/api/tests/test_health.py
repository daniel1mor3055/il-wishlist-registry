from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.config import get_settings
from app.db import get_session
from app.main import app

client = TestClient(app)

KEY = "k" * 32


@pytest.fixture
def no_overrides() -> Generator[None, None, None]:
    try:
        yield
    finally:
        app.dependency_overrides.clear()


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"]


def test_ready_checks_the_database():
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


class _DatabaseDown:
    def execute(self, *_args: object, **_kwargs: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused to db:5432"))


def test_ready_is_503_without_saying_why(no_overrides: None):
    app.dependency_overrides[get_session] = _DatabaseDown
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_only_liveness_skips_the_internal_key(monkeypatch: pytest.MonkeyPatch):
    """D70 exempts `GET /health` alone; readiness stays behind the key."""
    monkeypatch.setattr(get_settings(), "internal_api_key", KEY)
    assert client.get("/health").status_code == 200
    assert client.get("/health/ready").status_code == 404
    assert client.get("/health/ready", headers={"X-Internal-Key": KEY}).status_code == 200


#: D13's contact reveal. The only route allowed to say "payment", because it
#: hands over the couple's Bit handle so the guest can pay them somewhere else.
REVEAL = "/api/v1/public/registries/{slug}/payment-handle"


def test_no_payment_endpoints_exist():
    """D11 is a structural guarantee, so it gets a test rather than a comment.

    Nothing in this product may accept a payment. This asserts the surface has
    no route that even suggests one, and it will keep asserting that as the API
    grows through the last checkpoint.

    The reveal is exempt by name and read-only by assertion: a `POST` there
    would be the first step toward taking money, so the method set is part of
    the guarantee rather than an implementation detail.
    """
    paths = app.openapi()["paths"]
    forbidden = ("checkout", "payment", "charge", "card", "refund", "escrow")
    offenders = [p for p in paths if p != REVEAL and any(word in p.lower() for word in forbidden)]

    assert offenders == [], f"D11 violation: {offenders}"
    assert set(paths[REVEAL]) == {"get"}
