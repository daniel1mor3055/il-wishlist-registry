"""API entry point.

Module layout, per the architect brief. Boundaries are drawn where a service
would later be carved out:

    registry  registries, items, ordering, slug, lifecycle
    catalog   chain catalogs and the resolver port, extracted first
    gifting   reservations, self-reported purchases, contribution ledger
    identity  couples and magic links

Cross-module traffic goes through a module's service layer only. No module
imports another's models, and no foreign key crosses into catalog - catalog
output is snapshotted onto the item instead.

At C5 `registry` serves both the public read and the couple's own writes,
`catalog` holds the harvested seed and its search, `gifting` owns the reserve and
money paths, and `identity` owns the login stub every `/me` route depends on.
"""

import hmac
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from app import telemetry
from app.catalog.router import router as catalog_router
from app.config import get_settings
from app.gifting.owner_router import router as gifting_owner_router
from app.gifting.router import router as gifting_router
from app.gifting.service import GiftingError
from app.health import router as health_router
from app.identity.partners_router import router as partners_router
from app.identity.router import router as identity_router
from app.identity.service import AuthError
from app.logs import configure_logging
from app.observability import init_sentry
from app.ops_snapshot import read_snapshot
from app.registry.owner_router import router as owner_router
from app.registry.owner_service import OwnerError
from app.registry.router import router as registry_router

settings = get_settings()
configure_logging(settings.log_level)
init_sentry()

if problems := settings.production_problems():
    raise RuntimeError("Refusing to start in production: " + "; ".join(problems))

public_docs = settings.app_env != "production"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    with telemetry.running(read_snapshot):
        yield


app = FastAPI(
    lifespan=lifespan,
    title="IL Registry API",
    version=settings.version,
    description=(
        "Coordination layer for Israeli baby gift registries. "
        "Holds no money and has no checkout (D11)."
    ),
    docs_url="/docs" if public_docs else None,
    redoc_url="/redoc" if public_docs else None,
    openapi_url="/openapi.json" if public_docs else None,
)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.middleware("http")
async def require_internal_key(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    expected = get_settings().internal_api_key
    if not expected or request.url.path == "/health":
        return await call_next(request)
    supplied = request.headers.get("x-internal-key", "")
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    return await call_next(request)


app.add_middleware(telemetry.RequestMetrics)


@app.exception_handler(GiftingError)
@app.exception_handler(OwnerError)
@app.exception_handler(AuthError)
def handle_coded_error(
    request: Request, exc: GiftingError | OwnerError | AuthError
) -> JSONResponse:
    """One shape for every refused write: `{"detail": {"code": ...}}`.

    Same envelope as `HTTPException` on the read path, so the web has one error
    parser and one Hebrew lookup table rather than four.
    """
    detail: dict[str, object] = {"code": exc.code}
    remaining = getattr(exc, "remaining", None)
    if isinstance(remaining, int) and not isinstance(remaining, bool):
        detail["remaining"] = remaining
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


app.include_router(health_router)
app.include_router(registry_router)
app.include_router(gifting_router)
app.include_router(gifting_owner_router)
app.include_router(identity_router)
app.include_router(partners_router)
app.include_router(owner_router)
app.include_router(catalog_router)
