"""Scheduler and lock for the catalog sync. No live network."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.catalog.sync.chains import CHAINS, ChainSpec
from app.catalog.sync.types import SyncResult
from app.sync.models import CatalogSyncRun
from app.sync.runner import CATALOG_SYNC_LOCK_KEY, lock_key, run_chains, run_once, sync_enabled
from app.sync.scheduler import remaining_seconds, serve


def test_second_runner_exits_while_the_lock_is_held(
    session: Session,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Not the worker's default key, so a live catalog-sync process is left alone.
    private_key = CATALOG_SYNC_LOCK_KEY + 1
    monkeypatch.setenv("CATALOG_SYNC_ENABLED", "true")
    monkeypatch.setenv("CATALOG_SYNC_LOCK_KEY", str(private_key))
    assert lock_key() == private_key
    held = session.execute(
        text("SELECT pg_try_advisory_lock(:key)"),
        {"key": private_key},
    ).scalar()
    assert held
    try:
        with caplog.at_level(logging.INFO, logger="app.sync.runner"):
            assert run_once() == 0
        assert "already running" in caplog.text
    finally:
        session.execute(
            text("SELECT pg_advisory_unlock(:key)"),
            {"key": private_key},
        )


def test_a_disabled_worker_sleeps_without_fetching(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("CATALOG_SYNC_ENABLED", "false")
    assert sync_enabled() is False

    def boom(*_args: object, **_kwargs: object) -> SyncResult:
        raise AssertionError("fetched")

    def stop(_seconds: float) -> None:
        raise RuntimeError("slept")

    monkeypatch.setattr("app.sync.runner.sync_chain", boom)
    monkeypatch.setattr("app.sync.scheduler.run_once", boom)
    with caplog.at_level(logging.INFO, logger="app.sync.runner"):
        assert run_once() == 0
    assert "catalog sync disabled" in caplog.text
    caplog.clear()
    with (
        caplog.at_level(logging.INFO, logger="app.sync.scheduler"),
        pytest.raises(RuntimeError, match="slept"),
    ):
        serve(sleep=stop)
    assert "catalog sync disabled" in caplog.text


def test_the_interval_waits_after_a_success_and_runs_when_it_is_old() -> None:
    now = datetime(2026, 6, 1, tzinfo=UTC)
    assert remaining_seconds(None, now, 168) == 0.0
    assert remaining_seconds(now, now, 168) == 168 * 3600
    week_ago = now - timedelta(hours=168)
    assert remaining_seconds(week_ago, now, 168) == 0.0


def test_one_chain_failing_does_not_stop_the_next(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    def fake_sync(_session: Session, spec: ChainSpec, *, client: object) -> SyncResult:
        seen.append(spec.slug)
        if spec.slug == "shilav":
            raise RuntimeError("boom")
        return SyncResult(0, 0, 0, 0, (), None)

    monkeypatch.setattr("app.sync.runner.sync_chain", fake_sync)
    monkeypatch.setattr("app.sync.runner.MODE", "test-iso")
    run_chains(session, None, CHAINS[:2])

    rows = session.scalars(
        select(CatalogSyncRun).where(CatalogSyncRun.mode == "test-iso")
    ).all()
    by_slug = {row.chain_slug: row for row in rows}
    assert seen == ["shilav", "motsetsim"]
    assert by_slug["shilav"].error is not None
    assert "boom" in (by_slug["shilav"].error or "")
    assert by_slug["motsetsim"].error is None
