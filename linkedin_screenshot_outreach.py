#!/usr/bin/env python3
"""CLI: LinkedIn screenshot outreach — see linkedin/screenshot_outreach.py and README.md."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.screenshot_outreach import main

if __name__ == "__main__":
    main()
