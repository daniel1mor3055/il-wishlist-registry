"""Refuse a misconfigured production container before it migrates the database (D70)."""

from __future__ import annotations

import sys

from app.config import get_settings


def main() -> int:
    problems = get_settings().production_problems()
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
