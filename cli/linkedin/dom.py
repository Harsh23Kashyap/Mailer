#!/usr/bin/env python3
"""DOM outreach. Prefer: python3 main.py linkedin dom ..."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.dom_outreach import main

if __name__ == "__main__":
    main()
