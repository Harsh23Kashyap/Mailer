#!/usr/bin/env python3
"""Ghosted 1st-degree LinkedIn inbox re-engagement (reply-first, no job tone)."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.reengage_outreach import main

if __name__ == "__main__":
    main()
