"""The couple's own routes.

    GET    /me/registry                 the list as its owner sees it
    POST   /me/registry                 the create wizard
    PATCH  /me/registry                 names, story, city, address, payment, cover placement
    PUT    /me/registry/cover           upload a cover photo
    GET    /me/registry/cover           the couple's cover bytes, including unpublished
    DELETE /me/registry/cover          remove the upload
    POST   /me/registry/publish         make the link work
    POST   /me/registry/close           stop new gifts, keep the first stamp
    POST   /me/registry/reopen          clear the close stamp
    POST   /me/registry/items/catalog   add from the seeded catalog
    POST   /me/registry/items/manual    add something the catalog lacks
    POST   /me/registry/items/link      add a pasted shop product
    POST   /me/registry/envelope        add the envelope, if the wizard skipped it
    PATCH  /me/registry/items/{id}      item settings
    DELETE /me/registry/items/{id}      remove, or hide if a guest has acted

`/me` rather than `/registries/{slug}`: the path carries no identifier, so there
is no id to tamper with and no ownership comparison to forget. The session is
the only thing that says which registry this is.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Query, UploadFile, status
from fastapi.responses import Response

from app.catalog.resolve import ProductFetcherDep
from app.deps import CurrentCouple, DbSessionDep
from app.registry.needs import NeedsPage, needs_page
from app.registry.owner_schemas import (
    AddCatalogItemRequest,
    AddLinkItemRequest,
    AddManualItemRequest,
    CreateRegistryRequest,
    ItemPatch,
    OwnerItem,
    OwnerRegistry,
    RegistryPatch,
)
from app.registry.owner_service import (
    add_catalog_item,
    add_envelope,
    add_link_item,
    add_manual_item,
    close_registry,
    create_registry,
    get_registry,
    open_cover,
    patch_item,
    patch_registry,
    publish_registry,
    remove_cover,
    remove_item,
    reopen_registry,
    store_cover,
)

_OWNER_COVER_CACHE = "private, max-age=31536000, immutable"

router = APIRouter(prefix="/api/v1/me", tags=["editor"])


@router.get(
    "/registry",
    response_model=OwnerRegistry,
    responses={404: {"description": "Signed in, but no registry created yet"}},
)
def read_registry(couple: CurrentCouple, session: DbSessionDep) -> OwnerRegistry:
    return get_registry(session, couple=couple)


@router.get("/registry/needs", response_model=NeedsPage)
def read_needs(
    couple: CurrentCouple,
    session: DbSessionDep,
    chain: Annotated[list[str] | None, Query()] = None,
) -> NeedsPage:
    return needs_page(session, couple=couple, chains=[one[:40] for one in (chain or [])[:10]])


@router.post(
    "/registry",
    response_model=OwnerRegistry,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "This couple already has a registry"}},
)
def create(
    body: CreateRegistryRequest, couple: CurrentCouple, session: DbSessionDep
) -> OwnerRegistry:
    return create_registry(session, couple=couple, body=body)


@router.patch("/registry", response_model=OwnerRegistry)
def update_registry(
    body: RegistryPatch, couple: CurrentCouple, session: DbSessionDep
) -> OwnerRegistry:
    return patch_registry(session, couple=couple, body=body)


@router.put(
    "/registry/cover",
    response_model=OwnerRegistry,
    responses={
        413: {"description": "The file is over 10MB"},
        415: {"description": "Not a JPEG, PNG, WebP, or HEIC"},
    },
)
def upload_cover(
    couple: CurrentCouple,
    session: DbSessionDep,
    file: Annotated[UploadFile, File()],
) -> OwnerRegistry:
    try:
        return store_cover(session, couple=couple, stream=file.file)
    finally:
        file.file.close()


@router.get("/registry/cover")
def read_cover(couple: CurrentCouple, session: DbSessionDep) -> Response:
    data, mime = open_cover(session, couple=couple)
    return Response(content=data, media_type=mime, headers={"Cache-Control": _OWNER_COVER_CACHE})


@router.delete("/registry/cover", status_code=status.HTTP_204_NO_CONTENT)
def delete_cover(couple: CurrentCouple, session: DbSessionDep) -> None:
    remove_cover(session, couple=couple)


@router.post(
    "/registry/publish",
    response_model=OwnerRegistry,
    responses={409: {"description": "Nothing on the list to publish"}},
)
def publish(couple: CurrentCouple, session: DbSessionDep) -> OwnerRegistry:
    return publish_registry(session, couple=couple)


@router.post(
    "/registry/close",
    response_model=OwnerRegistry,
    responses={409: {"description": "The list is not published yet"}},
)
def close(couple: CurrentCouple, session: DbSessionDep) -> OwnerRegistry:
    return close_registry(session, couple=couple)


@router.post("/registry/reopen", response_model=OwnerRegistry)
def reopen(couple: CurrentCouple, session: DbSessionDep) -> OwnerRegistry:
    return reopen_registry(session, couple=couple)


@router.post(
    "/registry/items/catalog",
    response_model=OwnerItem,
    status_code=status.HTTP_201_CREATED,
)
def add_from_catalog(
    body: AddCatalogItemRequest, couple: CurrentCouple, session: DbSessionDep
) -> OwnerItem:
    return add_catalog_item(session, couple=couple, body=body)


@router.post(
    "/registry/items/manual",
    response_model=OwnerItem,
    status_code=status.HTTP_201_CREATED,
)
def add_by_hand(
    body: AddManualItemRequest, couple: CurrentCouple, session: DbSessionDep
) -> OwnerItem:
    return add_manual_item(session, couple=couple, body=body)


@router.post(
    "/registry/items/link",
    response_model=OwnerItem,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"description": "Already on the list, or the list is full"},
        422: {"description": "The link did not resolve to one product"},
    },
)
def add_by_link(
    body: AddLinkItemRequest,
    couple: CurrentCouple,
    session: DbSessionDep,
    fetch: ProductFetcherDep,
) -> OwnerItem:
    return add_link_item(session, couple=couple, body=body, fetch=fetch)


@router.post(
    "/registry/envelope",
    response_model=OwnerItem,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "This registry already has an envelope"}},
)
def add_the_envelope(couple: CurrentCouple, session: DbSessionDep) -> OwnerItem:
    return add_envelope(session, couple=couple)


@router.patch(
    "/registry/items/{item_id}",
    response_model=OwnerItem,
    responses={
        404: {"description": "No such item on this couple's registry"},
        409: {"description": "The change would undo something a guest already did"},
    },
)
def update_item(
    item_id: UUID, body: ItemPatch, couple: CurrentCouple, session: DbSessionDep
) -> OwnerItem:
    return patch_item(session, couple=couple, item_id=item_id, body=body)


@router.delete("/registry/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: UUID, couple: CurrentCouple, session: DbSessionDep) -> None:
    """204 whether the item was deleted or only hidden.

    Which one happened is visible in the next `GET /me/registry`, and the couple
    asked for the same thing either way: take it off the list.
    """
    remove_item(session, couple=couple, item_id=item_id)
