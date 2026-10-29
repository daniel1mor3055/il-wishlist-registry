"""Manual reconcile (`--once`) or the weekly loop (`--loop`)."""

from __future__ import annotations

import argparse
import logging
import os

from app.sync.runner import run_once
from app.sync.scheduler import serve


def main(argv: list[str] | None = None) -> int:
    level_name = os.environ.get("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(level=getattr(logging, level_name, logging.INFO))
    parser = argparse.ArgumentParser(prog="python -m app.sync")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--once", action="store_true")
    group.add_argument("--loop", action="store_true")
    args = parser.parse_args(argv)
    if args.loop:
        serve()
        return 0
    return run_once()


if __name__ == "__main__":
    raise SystemExit(main())
