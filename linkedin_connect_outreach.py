#!/usr/bin/env python3
"""Connection requests with ChatGPT notes from search screenshots."""

from bootstrap_runtime import ensure_runtime_deps

ensure_runtime_deps()

from linkedin.connect_outreach import main

if __name__ == "__main__":
    main()
