"""One full reconcile. A second process exits when the advisory lock is held."""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.catalog.derive import refresh_derived
from app.catalog.sync.chains import CHAINS, ChainSpec
from app.catalog.sync.http import PoliteClient
from app.catalog.sync.run import sync_chain
from app.catalog.sync.types import SyncResult
from app.db import SessionFactory
from app.identity.prune import prune_stale_auth
from app.registry.catalog_prices import apply_catalog_prices
from app.sync.models import CatalogSyncRun

logger = logging.getLogger(__name__)

CATALOG_SYNC_LOCK_KEY = 624623001
MODE = "full"


def sync_enabled() -> bool:
    raw = os.environ.get("CATALOG_SYNC_ENABLED", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def lock_key() -> int:
    raw = os.environ.get("CATALOG_SYNC_LOCK_KEY", "").strip()
    if not raw:
        return CATALOG_SYNC_LOCK_KEY
    try:
        return int(raw)
    except ValueError:
        return CATALOG_SYNC_LOCK_KEY


def run_once() -> int:
    if not sync_enabled():
        logger.info("catalog sync disabled")
        return 0
    session = SessionFactory()
    locked = False
    key = lock_key()
    try:
        locked = _try_lock(session, key)
        if not locked:
            logger.info("catalog sync already running")
            return 0
        with PoliteClient() as client:
            run_chains(session, client)
        refresh_derived(session)
        session.commit()
        prune_stale_auth(session)
        return 0
    finally:
        if locked:
            _unlock(session, key)
        session.close()


def run_chains(
    session: Session,
    client: PoliteClient | None,
    specs: tuple[ChainSpec, ...] = CHAINS,
) -> None:
    for spec in specs:
        _sync_one(session, client, spec)


def _sync_one(session: Session, client: PoliteClient | None, spec: ChainSpec) -> None:
    started = datetime.now(UTC)
    try:
        result = sync_chain(session, spec, client=client)
        applied = apply_catalog_prices(session, result.changes)
        _record(session, spec.slug, started, result, applied)
        session.commit()
    except Exception as exc:
        session.rollback()
        logger.exception("catalog sync failed for %s", spec.slug)
        failed = SyncResult(0, 0, 0, 0, (), str(exc)[:2000])
        _record(session, spec.slug, started, failed, 0)
        session.commit()


def _record(
    session: Session,
    chain_slug: str,
    started: datetime,
    result: SyncResult,
    applied: int,
) -> None:
    session.add(
        CatalogSyncRun(
            chain_slug=chain_slug,
            mode=MODE,
            started_at=started,
            finished_at=datetime.now(UTC),
            fetched=result.fetched,
            created=result.created,
            updated=result.updated,
            removed=result.removed,
            prices_applied=applied,
            error=result.error,
        )
    )


def _try_lock(session: Session, key: int) -> bool:
    locked = session.execute(
        text("SELECT pg_try_advisory_lock(:key)"),
        {"key": key},
    ).scalar()
    return bool(locked)


def _unlock(session: Session, key: int) -> None:
    try:
        session.execute(
            text("SELECT pg_advisory_unlock(:key)"),
            {"key": key},
        )
    except Exception:
        session.connection().invalidate()
