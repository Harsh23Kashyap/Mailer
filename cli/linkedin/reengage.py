#!/usr/bin/env python3
"""Ghosted inbox re-engagement. Prefer: python3 main.py linkedin reengage ..."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.reengage_outreach import main

if __name__ == "__main__":
    main()
