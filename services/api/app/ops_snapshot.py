"""The ops gauges' DB read; at the composition root so domain modules never import app.sync."""

from datetime import UTC, datetime, timedelta
from functools import lru_cache

from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.catalog.sync.chains import CHAINS
from app.config import get_settings
from app.identity.models import MailSend
from app.sync.models import CatalogSyncRun
from app.telemetry import Snapshot

CHAIN_SLUGS = tuple(chain.slug for chain in CHAINS)


@lru_cache
def _engine() -> Engine:
    return create_engine(
        get_settings().database_url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 2},
    )


def read_snapshot() -> Snapshot:
    with Session(_engine()) as session, session.begin():
        session.execute(text("SET LOCAL statement_timeout = 1000"))
        return snapshot(session, get_settings().mail_daily_cap)


def snapshot(session: Session, daily_cap: int) -> Snapshot:
    ratio = None
    if daily_cap > 0:
        since = datetime.now(UTC) - timedelta(days=1)
        sent = session.scalar(
            select(func.count()).select_from(MailSend).where(MailSend.created_at > since)
        )
        ratio = (sent or 0) / daily_cap

    run = CatalogSyncRun
    finished = (run.chain_slug.in_(CHAIN_SLUGS), run.finished_at.is_not(None))
    succeeded = dict(
        session.execute(
            select(run.chain_slug, func.max(run.finished_at))
            .where(*finished, run.error.is_(None))
            .group_by(run.chain_slug)
        ).all()
    )
    latest_failed = dict(
        session.execute(
            select(run.chain_slug, run.error.is_not(None))
            .where(*finished)
            .distinct(run.chain_slug)
            .order_by(run.chain_slug, run.finished_at.desc(), run.started_at.desc())
        ).all()
    )
    return Snapshot(
        mail_budget_ratio=ratio,
        catalog_last_success={
            slug: succeeded[slug].timestamp() if slug in succeeded else 0.0
            for slug in CHAIN_SLUGS
        },
        catalog_last_failed={slug: int(bool(latest_failed.get(slug))) for slug in CHAIN_SLUGS},
    )
