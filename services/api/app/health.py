import logging

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session

router = APIRouter(tags=["health"])

log = logging.getLogger(__name__)


class Health(BaseModel):
    status: str
    version: str
    env: str


@router.get("/health", response_model=Health)
def health() -> Health:
    """Liveness: no database, so a Postgres blip does not restart the process."""
    settings = get_settings()
    return Health(status="ok", version=settings.version, env=settings.app_env)


@router.get("/health/ready")
def ready(session: Session = Depends(get_session)) -> JSONResponse:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        log.warning("readiness check failed: %s", type(exc).__name__)
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})
