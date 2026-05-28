#!/usr/bin/env python3
"""Quick diagnostic: login, search cards, optional vision on first batch."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright

from linkedin.context import build_run, search_url_for_page
from linkedin.screenshot_outreach import (
    capture_search_batches,
    find_result_cards,
    write_copy_paste_outputs,
)
from linkedin.browser_session import login_linkedin, persistent_context, sleep
from linkedin.openai_vision import analyze_search_screenshot
from config import settings as config
from config import environment as p2


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", dest="search_url", default="")
    parser.add_argument("--company", default="")
    parser.add_argument("--role", default="")
    args = parser.parse_args()

    outreach = build_run(
        company=args.company or None,
        role=args.role or None,
        search_url=args.search_url or None,
    )
    output_dir = outreach.screenshot_msgs_dir

    print("LinkedIn outreach diagnostic")
    print(f"Company: {outreach.company} | Role: {outreach.role}")
    print(f"OPENAI_API_KEYS: {len(p2.OPENAI_API_KEYS)} loaded")
    print(f"LINKEDIN_EMAIL: {p2.LINKEDIN_EMAIL[:3]}..." if p2.LINKEDIN_EMAIL else "MISSING")

    with sync_playwright() as pw:
        ctx = persistent_context(pw)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if not login_linkedin(page, debug_shots=True):
            print("FAIL: login")
            ctx.close()
            return 1
        print("OK: login")

        url = search_url_for_page(outreach.search_url, 1)
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        sleep(p2.LINKEDIN_SEARCH_WAIT_MIN, p2.LINKEDIN_SEARCH_WAIT_MAX)
        cards = find_result_cards(page)
        n = cards.count()
        print(f"OK: search cards found = {n}")
        if n == 0:
            page.screenshot(path=str(output_dir / "diagnostic_search.png"), full_page=True)
            output_dir.mkdir(parents=True, exist_ok=True)
            print(f"Saved {output_dir / 'diagnostic_search.png'}")
            ctx.close()
            return 2

        shots = capture_search_batches(
            page, pages=1, batch_size=3, output_dir=output_dir, search_url=outreach.search_url
        )
        print(f"OK: screenshots = {[s.name for s in shots]}")

        if p2.OPENAI_API_KEYS and shots:
            people = analyze_search_screenshot(
                shots[0],
                batch_index=1,
                resume_link=p2.RESUME_LINK or "",
                company=outreach.company,
                role=outreach.role,
            )
            print(f"OK: vision returned {len(people)} people")
            for person in people:
                print(f"  - {person.get('name')}: {person.get('action')} ({len(person.get('message',''))} chars)")
            write_copy_paste_outputs(
                people, output_dir, company=outreach.company, role=outreach.role
            )
        else:
            print("SKIP: vision (no OPENAI_API_KEYS)")

        ctx.close()
    print("Done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
