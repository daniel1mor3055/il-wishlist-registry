"""Delete auth rows nothing can use any more. Called once per catalog-sync run."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, or_
from sqlalchemy.orm import Session as DbSession

from app.identity.models import LoginToken, MailSend, Session

log = logging.getLogger(__name__)

LOGIN_TOKEN_RETENTION = timedelta(days=7)
SESSION_RETENTION = timedelta(days=30)
#: Must outlast the longest D69 cap window (a rolling day).
MAIL_SEND_RETENTION = timedelta(days=2)


def prune_stale_auth(session: DbSession, *, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(UTC)
    token_cutoff = now - LOGIN_TOKEN_RETENTION
    session_cutoff = now - SESSION_RETENTION
    statements = {
        "login_tokens": delete(LoginToken).where(
            or_(LoginToken.used_at < token_cutoff, LoginToken.expires_at < token_cutoff)
        ),
        "sessions": delete(Session).where(
            or_(Session.revoked_at < session_cutoff, Session.expires_at < session_cutoff)
        ),
        "mail_sends": delete(MailSend).where(MailSend.created_at < now - MAIL_SEND_RETENTION),
    }
    counts = {
        table: session.execute(stmt, execution_options={"synchronize_session": False}).rowcount
        for table, stmt in statements.items()
    }
    session.commit()
    log.info("pruned stale auth rows: %s", counts)
    return counts
