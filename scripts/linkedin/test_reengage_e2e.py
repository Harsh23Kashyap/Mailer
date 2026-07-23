#!/usr/bin/env python3
"""E2E smoke test for linkedin reengage (dry-run, small slice)."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-engage E2E dry-run smoke test")
    parser.add_argument("--start-from", type=int, default=165)
    parser.add_argument("--inbox-limit", type=int, default=180)
    parser.add_argument("--count", type=int, default=16, help="Rows to process (from start-from)")
    args = parser.parse_args()

    limit = args.start_from + args.count - 1
    cmd = [
        sys.executable,
        str(ROOT / "main.py"),
        "linkedin",
        "reengage",
        "--dry-run",
        "--min-days",
        "7",
        "--inbox-limit",
        str(max(limit, args.inbox_limit)),
        "--start-from",
        str(args.start_from),
        "--max-sends",
        "5",
    ]
    print("Running:", " ".join(cmd))
    raise SystemExit(subprocess.call(cmd, cwd=str(ROOT)))


if __name__ == "__main__":
    main()
