#!/usr/bin/env python3
"""Connect + note outreach. Prefer: python3 main.py linkedin connect ..."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.connect_outreach import main

if __name__ == "__main__":
    main()
