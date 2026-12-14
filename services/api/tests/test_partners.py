"""One partner on the couple's list (D65).

The web owns the Hebrew. These tests stay on codes, ids, and counts.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.gifting.models import Blessing
from app.identity.models import Couple, CoupleInvite, CoupleMember
from app.main import app
from app.registry.models import Registry
from tests.factories import add_product, make_couple, make_registry, sign_in

AUTH = "/api/v1/auth"
ME = "/api/v1/me"


@pytest.fixture
def mailed(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    box: list[dict[str, str]] = []

    def capture(**kwargs: str) -> bool:
        box.append(kwargs)
        return True

    monkeypatch.setattr("app.identity.partners.send_partner_invite", capture)
    return box


def _headers(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


def _owner(session: Session, email: str) -> tuple[Couple, Registry, dict[str, str]]:
    couple = make_couple(session, email=email)
    registry = make_registry(session, couple=couple)
    return couple, registry, _headers(sign_in(session, couple))


def _invite(
    client: TestClient,
    headers: dict[str, str],
    email: str,
    mailed: list[dict[str, str]],
) -> str:
    response = client.post(f"{ME}/partners/invite", headers=headers, json={"email": email})
    assert response.status_code == 201, response.text
    assert mailed[-1]["to"] == email
    assert "/editor/invite?token=" in mailed[-1]["link"]
    return mailed[-1]["link"].split("token=", 1)[1]


def _accept(client: TestClient, token: str, keep: str):
    return client.post(f"{AUTH}/invites/accept", json={"token": token, "keep": keep})


def _preview(client: TestClient, token: str):
    return client.post(f"{AUTH}/invites/lookup", json={"token": token})


def test_a_new_address_joins_and_can_add_to_the_same_list(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    couple, registry, headers = _owner(session, "owner@example.com")
    token = _invite(client, headers, "partner@example.com", mailed)
    preview = _preview(client, token)

    assert preview.status_code == 200
    body = preview.json()
    assert body["existingList"] is None
    assert body["inviterNames"] == registry.couple_names
    assert body["registryTitle"] == registry.couple_names
    assert body["email"] == "partner@example.com"

    accepted = _accept(client, token, "theirs")
    assert accepted.status_code == 201
    signed_in = accepted.json()
    assert signed_in["coupleId"] == str(couple.id)
    assert signed_in["hasRegistry"] is True

    partner_headers = _headers(signed_in["sessionToken"])
    owner_list = client.get(f"{ME}/registry", headers=headers).json()
    partner_list = client.get(f"{ME}/registry", headers=partner_headers).json()
    assert partner_list["slug"] == owner_list["slug"]

    added = client.post(
        f"{ME}/registry/items/manual",
        headers=partner_headers,
        json={"title": "Blanket"},
    )
    assert added.status_code == 201
    again = client.get(f"{ME}/registry", headers=headers).json()
    assert any(item["title"] == "Blanket" for item in again["items"])


def test_accepting_an_empty_list_deletes_it(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    owner, _registry, headers = _owner(session, "owner-empty@example.com")
    other = make_couple(session, email="ada@example.com")
    other_list = make_registry(session, couple=other)
    add_product(session, other_list)
    token = _invite(client, headers, "ada@example.com", mailed)
    preview = _preview(client, token).json()["existingList"]

    assert preview["itemCount"] == 1
    assert preview["published"] is True
    assert preview["names"] == other_list.couple_names

    accepted = _accept(client, token, "theirs")
    assert accepted.status_code == 201
    assert accepted.json()["coupleId"] == str(owner.id)

    other_id = other.id
    list_id = other_list.id
    session.expunge_all()
    assert session.get(Registry, list_id) is None
    assert session.get(Couple, other_id) is None
    moved = session.scalar(select(CoupleMember).where(CoupleMember.email == "ada@example.com"))
    assert moved is not None
    assert moved.couple_id == owner.id
    assert moved.role == "partner"


def test_accepting_a_list_with_guest_history_unpublishes_it(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    owner, _registry, headers = _owner(session, "owner-hist@example.com")
    other = make_couple(session, email="bea@example.com")
    other_list = make_registry(session, couple=other, published=True)
    session.add(
        Blessing(
            registry_id=other_list.id,
            guest_id=uuid4(),
            message="thanks",
            idempotency_key=uuid4().hex,
        )
    )
    session.flush()
    token = _invite(client, headers, "bea@example.com", mailed)

    accepted = _accept(client, token, "theirs")
    assert accepted.status_code == 201

    list_id = other_list.id
    other_id = other.id
    session.expunge_all()
    kept = session.get(Registry, list_id)
    assert kept is not None
    assert kept.published_at is None
    kept_couple = session.get(Couple, other_id)
    assert kept_couple is not None
    assert kept_couple.email is None
    blessings = session.scalar(
        select(func.count()).select_from(Blessing).where(Blessing.registry_id == list_id)
    )
    assert blessings == 1
    moved = session.scalar(select(CoupleMember).where(CoupleMember.email == "bea@example.com"))
    assert moved is not None
    assert moved.couple_id == owner.id
    assert moved.role == "partner"


def test_keep_mine_declines_and_stays_on_the_old_list(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    _owner_couple, _registry, headers = _owner(session, "owner-stay@example.com")
    other = make_couple(session, email="cara@example.com")
    make_registry(session, couple=other)
    token = _invite(client, headers, "cara@example.com", mailed)

    accepted = _accept(client, token, "mine")
    assert accepted.status_code == 201
    body = accepted.json()
    assert body["coupleId"] == str(other.id)
    assert body["hasRegistry"] is True

    again = _accept(client, token, "mine")
    assert again.status_code == 410
    assert again.json()["detail"]["code"] == "invite_used"

    partners = client.get(f"{ME}/partners", headers=headers).json()
    assert all(member["role"] != "partner" for member in partners["members"])
    session.expunge_all()
    invite = session.scalar(
        select(CoupleInvite).where(CoupleInvite.email == "cara@example.com")
    )
    assert invite is not None
    assert invite.declined_at is not None
    assert invite.accepted_at is None


def test_an_expired_or_unknown_invite_is_refused(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    _couple, _registry, headers = _owner(session, "owner-stale@example.com")
    missing = _preview(client, "x" * 40)
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "invite_invalid"

    token = _invite(client, headers, "dina@example.com", mailed)
    row = session.scalar(select(CoupleInvite).where(CoupleInvite.email == "dina@example.com"))
    assert row is not None
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    session.flush()

    expired = _preview(client, token)
    assert expired.status_code == 410
    assert expired.json()["detail"]["code"] == "invite_expired"
    refused = _accept(client, token, "theirs")
    assert refused.status_code == 410
    assert refused.json()["detail"]["code"] == "invite_expired"


def test_a_used_invite_cannot_be_read_or_accepted_again(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    _couple, _registry, headers = _owner(session, "owner-once@example.com")
    token = _invite(client, headers, "eli@example.com", mailed)
    assert _accept(client, token, "theirs").status_code == 201

    again = _accept(client, token, "theirs")
    assert again.status_code == 410
    assert again.json()["detail"]["code"] == "invite_used"
    preview = _preview(client, token)
    assert preview.status_code == 410
    assert preview.json()["detail"]["code"] == "invite_used"


def test_no_route_carries_a_token_in_its_path() -> None:
    """Uvicorn's access log records paths, so a mailed token travels in a body only."""
    assert [path for path in app.openapi()["paths"] if "token" in path.lower()] == []


def test_a_partner_cannot_remove_the_owner(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    _couple, _registry, headers = _owner(session, "owner-guard@example.com")
    token = _invite(client, headers, "fran@example.com", mailed)
    partner = _headers(_accept(client, token, "theirs").json()["sessionToken"])
    owner_id = next(
        member["id"]
        for member in client.get(f"{ME}/partners", headers=headers).json()["members"]
        if member["role"] == "owner"
    )

    response = client.delete(f"{ME}/partners/{owner_id}", headers=partner)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "not_owner"


def test_removing_the_partner_kills_their_session(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    _couple, _registry, headers = _owner(session, "owner-drop@example.com")
    token = _invite(client, headers, "gadi@example.com", mailed)
    partner_token = _accept(client, token, "theirs").json()["sessionToken"]
    partner_headers = _headers(partner_token)
    partner_id = next(
        member["id"]
        for member in client.get(f"{ME}/partners", headers=headers).json()["members"]
        if member["role"] == "partner"
    )

    removed = client.delete(f"{ME}/partners/{partner_id}", headers=headers)
    assert removed.status_code == 200
    assert all(member["role"] != "partner" for member in removed.json()["members"])
    after = client.get(f"{ME}/registry", headers=partner_headers)
    assert after.status_code == 401


def test_a_partner_can_leave(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    _couple, _registry, headers = _owner(session, "owner-leave@example.com")
    refused = client.post(f"{ME}/partners/leave", headers=headers)
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "owner_cannot_leave"

    token = _invite(client, headers, "hana@example.com", mailed)
    partner_headers = _headers(_accept(client, token, "theirs").json()["sessionToken"])
    left = client.post(f"{ME}/partners/leave", headers=partner_headers)
    assert left.status_code == 204
    assert client.get(f"{ME}/registry", headers=partner_headers).status_code == 401
    assert client.get(f"{ME}/registry", headers=headers).status_code == 200
    session.expunge_all()
    left_member = session.scalar(
        select(CoupleMember).where(CoupleMember.email == "hana@example.com")
    )
    assert left_member is None


def test_a_second_partner_is_refused(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    _couple, _registry, headers = _owner(session, "owner-full@example.com")
    token = _invite(client, headers, "ira@example.com", mailed)
    assert _accept(client, token, "theirs").status_code == 201
    again = client.post(
        f"{ME}/partners/invite",
        headers=headers,
        json={"email": "jade@example.com"},
    )
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "partner_exists"


def test_inviting_your_own_address_is_refused(
    client: TestClient, session: Session, mailed: list[dict[str, str]]
) -> None:
    couple, _registry, headers = _owner(session, "owner-self@example.com")
    response = client.post(
        f"{ME}/partners/invite", headers=headers, json={"email": couple.email}
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "own_email"
    assert mailed == []
