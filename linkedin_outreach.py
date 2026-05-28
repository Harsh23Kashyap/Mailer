#!/usr/bin/env python3
"""Deprecated: use linkedin_dom_outreach.py (same behavior)."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.dom_outreach import main

if __name__ == "__main__":
    main()
