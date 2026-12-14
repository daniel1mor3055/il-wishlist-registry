"""Manual reconcile (`--once`) or the weekly loop (`--loop`)."""

from __future__ import annotations

import argparse

import sentry_sdk

from app.config import get_settings
from app.logs import configure_logging
from app.observability import init_sentry
from app.sync.runner import run_once
from app.sync.scheduler import serve


def main(argv: list[str] | None = None) -> int:
    configure_logging(get_settings().log_level)
    init_sentry()
    parser = argparse.ArgumentParser(prog="python -m app.sync")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--once", action="store_true")
    group.add_argument("--loop", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.loop:
            serve()
            return 0
        return run_once()
    except Exception:
        sentry_sdk.capture_exception()
        raise
    finally:
        sentry_sdk.flush()


if __name__ == "__main__":
    raise SystemExit(main())
