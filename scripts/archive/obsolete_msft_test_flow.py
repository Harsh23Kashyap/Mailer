#!/usr/bin/env python3
"""ARCHIVED — broken. Use scripts/linkedin/test_linkedin_search_flow.py instead."""

from __future__ import annotations

import sys
from pathlib import Path

print(
    "This script is obsolete (old msft_* / linkedin_microsoft_* imports).\n"
    "Use: python3 scripts/linkedin/test_linkedin_search_flow.py --company Microsoft",
    file=sys.stderr,
)
sys.exit(1)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from linkedin_microsoft_screenshot_msgs import (  # noqa: E402
    OUTPUT_DIR,
    capture_search_batches,
    find_result_cards,
    write_copy_paste_outputs,
    _search_url_for_page,
)
from msft_linkedin_session import login_linkedin, persistent_context, sleep
from msft_outreach_vision import analyze_search_screenshot
from config import settings as config
from config import environment as p2


def main() -> int:
    print("Outreach flow diagnostic")
    print(f"OPENAI_API_KEY: {'set' if p2.OPENAI_API_KEY else 'MISSING'}")
    print(f"LINKEDIN_EMAIL: {p2.LINKEDIN_EMAIL[:3]}..." if p2.LINKEDIN_EMAIL else "MISSING")

    with sync_playwright() as pw:
        ctx = persistent_context(pw)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if not login_linkedin(page, debug_shots=True):
            print("FAIL: login")
            ctx.close()
            return 1
        print("OK: login")

        url = _search_url_for_page(config.LINKEDIN_MICROSOFT_SEARCH_URL, 1)
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        sleep(p2.LINKEDIN_SEARCH_WAIT_MIN, p2.LINKEDIN_SEARCH_WAIT_MAX)
        cards = find_result_cards(page)
        n = cards.count()
        print(f"OK: search cards found = {n}")
        if n == 0:
            page.screenshot(path=str(OUTPUT_DIR / "diagnostic_search.png"), full_page=True)
            print(f"Saved {OUTPUT_DIR / 'diagnostic_search.png'}")
            ctx.close()
            return 2

        shots = capture_search_batches(page, pages=1, batch_size=3, output_dir=OUTPUT_DIR)
        print(f"OK: screenshots = {[s.name for s in shots]}")

        if p2.OPENAI_API_KEY and shots:
            people = analyze_search_screenshot(shots[0], batch_index=1, resume_link=p2.RESUME_LINK or "")
            print(f"OK: vision returned {len(people)} people")
            for p in people:
                print(f"  - {p.get('name')}: {p.get('action')} ({len(p.get('message',''))} chars)")
            write_copy_paste_outputs(people, OUTPUT_DIR)
        else:
            print("SKIP: vision (no OPENAI_API_KEY)")

        ctx.close()
    print("Done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
