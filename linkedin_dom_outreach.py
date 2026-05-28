#!/usr/bin/env python3
"""CLI: LinkedIn DOM outreach — see linkedin/dom_outreach.py and README.md."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.dom_outreach import main

if __name__ == "__main__":
    main()
