#!/usr/bin/env python3
"""Legacy screenshot msgs alias. Prefer: python3 main.py linkedin msgs ..."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.screenshot_outreach import main

if __name__ == "__main__":
    main()
