"""Sleep until the last successful sync is older than the interval, then run."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionFactory
from app.sync.models import CatalogSyncRun
from app.sync.runner import run_once, sync_enabled

logger = logging.getLogger(__name__)


def sync_interval_hours() -> int:
    raw = os.environ.get("CATALOG_SYNC_INTERVAL_HOURS", "168")
    try:
        hours = int(raw)
    except ValueError:
        return 168
    return hours if hours > 0 else 168


def seconds_until_due(session: Session, now: datetime | None = None) -> float:
    moment = now or datetime.now(UTC)
    last = session.scalar(
        select(func.max(CatalogSyncRun.finished_at)).where(CatalogSyncRun.error.is_(None))
    )
    if isinstance(last, datetime) and last.tzinfo is None:
        last = last.replace(tzinfo=UTC)
    stored = last if isinstance(last, datetime) else None
    return remaining_seconds(stored, moment, sync_interval_hours())


def remaining_seconds(last: datetime | None, now: datetime, hours: int) -> float:
    if last is None:
        return 0.0
    remaining = (last + timedelta(hours=hours) - now).total_seconds()
    return max(0.0, remaining)


def serve(sleep: Callable[[float], None] = time.sleep) -> None:
    if not sync_enabled():
        logger.info("catalog sync disabled")
        while True:
            sleep(sync_interval_hours() * 3600)
    while True:
        session = SessionFactory()
        try:
            wait = seconds_until_due(session)
        finally:
            session.close()
        if wait <= 0:
            run_once()
            wait = sync_interval_hours() * 3600
            logger.info("catalog sync finished; sleeping %s hours", sync_interval_hours())
        sleep(wait)
