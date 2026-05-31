#!/usr/bin/env python3
"""Screenshot search outreach. Prefer: python3 main.py linkedin screenshot ..."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.screenshot_outreach import main

if __name__ == "__main__":
    main()
