"""One JSON object per log line, which Railway parses for `level` and `message`."""

from __future__ import annotations

import json
import logging
import re
import sys
import traceback
from datetime import UTC, datetime
from types import TracebackType

from app.config import get_settings

_LEVELS = {"WARNING": "warn", "CRITICAL": "error"}
# Postgres repeats the offending key values (emails, phone numbers) on its DETAIL line.
_PG_DETAIL = re.compile(r"^DETAIL: .*$", re.MULTILINE)
# Arguments of these templates are counts, statuses, chain slugs or exception class names.
_SAFE_MESSAGES = frozenset(
    {
        "magic link suppressed: not allowed",
        "magic link suppressed: no client source",
        "magic link suppressed: rate limited",
        "pruned stale auth rows: %s",
        "readiness check failed: %s",
        "mail send failed: %s",
        "mail send refused: status %s",
        "catalog sync disabled",
        "catalog sync already running",
        "catalog sync failed for %s",
        "catalog sync finished; sleeping %s hours",
        "catalog sync for %s stopped: time budget exceeded",
        "catalog sync for %s stopped: rate limited after %s products",
        "catalog sync for %s refused removals: %s of %s live rows",
        "catalog sync for %s refused removals: empty product sitemap",
        "products.json unavailable; falling back to js for %s handles",
        "otlp telemetry disabled: endpoint or authorization rejected",
        "otlp telemetry failed to start",
        "Started server process [%d]",
        "Waiting for application startup.",
        "Application startup complete.",
        "Application startup failed. Exiting.",
        "Uvicorn running on %s://%s:%d (Press CTRL+C to quit)",
        "Exception in ASGI application\n",
        "Shutting down",
        "Waiting for application shutdown.",
        "Application shutdown complete.",
        "Finished server process [%d]",
    }
)


def redact_pg_detail(text: str) -> str:
    return _PG_DETAIL.sub("DETAIL: [redacted]", text)


def _allowlisted(record: logging.LogRecord) -> bool:
    return isinstance(record.msg, str) and record.msg in _SAFE_MESSAGES


def safe_message(record: logging.LogRecord) -> str:
    return record.getMessage() if _allowlisted(record) else "[redacted]"


def _frames(tb: TracebackType | None) -> list[str]:
    return [
        f"{frame.f_globals.get('__name__', '?')}:{frame.f_code.co_name}:{lineno}"
        for frame, lineno in traceback.walk_tb(tb)
    ]


class JsonLineFormatter(logging.Formatter):
    def __init__(self, *, production: bool = True) -> None:
        super().__init__()
        self.production = production

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": _LEVELS.get(record.levelname, record.levelname.lower()),
            "logger": record.name,
            "message": safe_message(record) if self.production else record.getMessage(),
        }
        if record.exc_info and record.exc_info[0]:
            if self.production:
                entry["exception"] = record.exc_info[0].__name__
                entry["frames"] = _frames(record.exc_info[2])
            else:
                entry["exception"] = redact_pg_detail(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False)


def _production_record(record: logging.LogRecord) -> bool:
    """Drops uvicorn access lines and other unlisted info chatter; warnings stay, redacted."""
    return record.levelno >= logging.WARNING or _allowlisted(record)


def configure_logging(level: str) -> None:
    """Root owns the only handler; uvicorn's loggers propagate to it and keep their own levels."""
    production = get_settings().app_env == "production"
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLineFormatter(production=production))
    if production:
        handler.addFilter(_production_record)
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.getLevelNamesMapping().get(level.upper(), logging.INFO))
    for name in ("uvicorn", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
