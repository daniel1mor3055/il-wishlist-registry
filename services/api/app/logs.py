"""One JSON object per log line, which Railway parses for `level` and `message`."""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime

_LEVELS = {"WARNING": "warn", "CRITICAL": "error"}
# Postgres repeats the offending key values (emails, phone numbers) on its DETAIL line.
_PG_DETAIL = re.compile(r"^DETAIL: .*$", re.MULTILINE)


def redact_pg_detail(text: str) -> str:
    return _PG_DETAIL.sub("DETAIL: [redacted]", text)


class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, str] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": _LEVELS.get(record.levelname, record.levelname.lower()),
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = redact_pg_detail(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level: str) -> None:
    """Root and uvicorn's loggers share one stdout handler; uvicorn keeps its own levels."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLineFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.getLevelNamesMapping().get(level.upper(), logging.INFO))
    for name in ("uvicorn", "uvicorn.access"):
        logging.getLogger(name).handlers = [handler]
