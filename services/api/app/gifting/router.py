"""Guest write routes.

Every route is scoped to a registry slug, including the two that act on a
reservation the client already holds an id for. The architect brief had those at
`/public/reservations/{id}`; carrying the slug costs a path segment and buys two
things - the per-registry guest cookie stays derivable from the URL the browser
is on, and the registry's own state gates the write.

Two headers carry what the guest is, and neither is a login:

    X-Guest-Id       the per-registry cookie the web app mints on first write
    Idempotency-Key  one per user action, so a double tap or a back-button
                     re-POST cannot become a second hold

Holds, contributions and blessings also take `X-Client-IP` for the hourly caps
in `limits`; reports and releases are uncapped, they only move a guest's own hold.

Errors are codes. `GiftingError` is translated centrally in `main`, so no
Hebrew, and no leaking of which of "wrong id" or "not yours" happened.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.gifting.limits import hash_client_ip
from app.gifting.schemas import (
    BlessingRequest,
    ContributeRequest,
    ContributionView,
    MyHoldsView,
    PaymentHandleView,
    ReportRequest,
    ReservationBatchView,
    ReservationView,
    ReserveRequest,
    ShippingAddressView,
)
from app.gifting.service import (
    add_blessing,
    contribute,
    list_my_holds,
    release_reservation,
    report_reservation,
    reserve_item,
    reveal_payment_handle,
    reveal_shipping_address,
)

router = APIRouter(prefix="/api/v1/public", tags=["gifting"])

GUEST_ID = Header(alias="X-Guest-Id", description="Per-registry guest cookie value")
IDEMPOTENCY_KEY = Header(alias="Idempotency-Key", max_length=64, min_length=8)
CLIENT_IP = Header(None, alias="X-Client-IP", description="Visitor IP relayed by the web app")


@router.post(
    "/registries/{slug}/items/{item_id}/reservations",
    response_model=ReservationBatchView,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"description": "Replay of an earlier identical request"},
        409: {"description": "Race lost, registry closed, or item not reservable"},
        429: {"description": "Hourly hold cap reached"},
    },
)
def create_reservation(
    slug: str,
    item_id: UUID,
    response: Response,
    body: ReserveRequest | None = None,
    guest_id: UUID = GUEST_ID,
    idempotency_key: str = IDEMPOTENCY_KEY,
    client_ip: str | None = CLIENT_IP,
    session: Session = Depends(get_session),
) -> ReservationBatchView:
    view, created = reserve_item(
        session,
        slug=slug,
        item_id=item_id,
        guest_id=guest_id,
        idempotency_key=idempotency_key,
        quantity=1 if body is None else body.quantity,
        ip_hash=hash_client_ip(client_ip),
    )
    if not created:
        response.status_code = status.HTTP_200_OK
    return view


@router.post(
    "/registries/{slug}/reservations/{reservation_id}/report",
    response_model=ReservationView,
    responses={404: {"description": "No such reservation for this guest"}},
)
def report(
    slug: str,
    reservation_id: UUID,
    body: ReportRequest,
    guest_id: UUID = GUEST_ID,
    session: Session = Depends(get_session),
) -> ReservationView:
    return report_reservation(
        session,
        slug=slug,
        reservation_id=reservation_id,
        guest_id=guest_id,
        purchased=body.purchased,
        giver_name=body.giver_name,
    )


@router.delete(
    "/registries/{slug}/reservations/{reservation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"description": "No such reservation for this guest"}},
)
def release(
    slug: str,
    reservation_id: UUID,
    guest_id: UUID = GUEST_ID,
    session: Session = Depends(get_session),
) -> None:
    release_reservation(session, slug=slug, reservation_id=reservation_id, guest_id=guest_id)


@router.post(
    "/registries/{slug}/items/{item_id}/contributions",
    response_model=ContributionView,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"description": "Replay of an earlier identical request"},
        409: {"description": "Registry closed, or the item takes no money"},
        429: {"description": "Hourly contribution cap reached"},
    },
)
def create_contribution(
    slug: str,
    item_id: UUID,
    body: ContributeRequest,
    response: Response,
    guest_id: UUID = GUEST_ID,
    idempotency_key: str = IDEMPOTENCY_KEY,
    client_ip: str | None = CLIENT_IP,
    session: Session = Depends(get_session),
) -> ContributionView:
    view, created = contribute(
        session,
        slug=slug,
        item_id=item_id,
        guest_id=guest_id,
        idempotency_key=idempotency_key,
        amount_agorot=body.amount_agorot,
        ip_hash=hash_client_ip(client_ip),
    )
    if not created:
        response.status_code = status.HTTP_200_OK
    return view


@router.post(
    "/registries/{slug}/blessings",
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "No such gift for this guest"},
        429: {"description": "Hourly blessing cap reached"},
    },
)
def create_blessing(
    slug: str,
    body: BlessingRequest,
    guest_id: UUID = GUEST_ID,
    idempotency_key: str = IDEMPOTENCY_KEY,
    client_ip: str | None = CLIENT_IP,
    session: Session = Depends(get_session),
) -> None:
    """201 with an empty body, always. A blessing is private (D17)."""
    add_blessing(
        session,
        slug=slug,
        guest_id=guest_id,
        idempotency_key=idempotency_key,
        giver_name=body.giver_name,
        message=body.message,
        reservation_id=body.reservation_id,
        contribution_id=body.contribution_id,
        ip_hash=hash_client_ip(client_ip),
    )


@router.get(
    "/registries/{slug}/holds",
    response_model=MyHoldsView,
    responses={404: {"description": "No such registry"}},
)
def my_holds(
    slug: str,
    guest_id: UUID = GUEST_ID,
    session: Session = Depends(get_session),
) -> MyHoldsView:
    """This guest's still-held units. Empty if they have none, never anyone else's."""
    return list_my_holds(session, slug=slug, guest_id=guest_id)


@router.get(
    "/registries/{slug}/payment-handle",
    response_model=PaymentHandleView,
    responses={404: {"description": "No registry, or the couple set no handle"}},
)
def payment_handle(
    slug: str,
    session: Session = Depends(get_session),
) -> PaymentHandleView:
    """The D13 reveal. No guest id: this is a read, and it identifies nobody."""
    return reveal_payment_handle(session, slug=slug)


@router.get(
    "/registries/{slug}/shipping-address",
    response_model=ShippingAddressView,
    responses={404: {"description": "No registry, or the couple set no street"}},
)
def shipping_address(
    slug: str,
    session: Session = Depends(get_session),
) -> ShippingAddressView:
    """The D49 reveal. Same shape as D13: a read, identifying nobody."""
    return reveal_shipping_address(session, slug=slug)
