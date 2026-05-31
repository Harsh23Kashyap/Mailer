#!/usr/bin/env python3
"""E2E: open a profile DM, fill a test message, send, print verification diagnostics."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright

from linkedin.browser_session import login_linkedin, persistent_context
from linkedin.message_composer import (
    _composer_body,
    _last_outbound_text,
    _populate_composer,
    _thread_state,
    _wait_for_composer,
    _wait_for_send_enabled,
    prepare_composer_for_send,
    scroll_composer_after_thread_check,
    send_message_in_composer,
)
from linkedin.send_message import _goto_profile, _wait_for_composer_or_thread, open_message_on_profile

TEST_MARKER = "E2E_TEST_MARKER_20260528"
TEST_MESSAGE = (
    f"Hi — {TEST_MARKER}: available to join by end of July. "
    "Automated composer send test; please ignore."
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile-url",
        default="https://www.linkedin.com/in/neeshantksingh/",
        help="LinkedIn profile to open Message on",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fill composer and check Send enabled; do not click Send",
    )
    parser.add_argument("--send", action="store_true", help="Actually attempt send")
    args = parser.parse_args()
    if not args.dry_run and not args.send:
        print("Use --dry-run or --send")
        return 2

    with sync_playwright() as pw:
        context = persistent_context(pw)
        page = context.new_page()
        if not login_linkedin(page):
            print("Login failed")
            return 1

        name = "E2E test"
        if not _goto_profile(page, args.profile_url):
            print("Profile load failed")
            return 1
        if not open_message_on_profile(page):
            print("Could not open Message overlay")
            return 1
        if not _wait_for_composer_or_thread(page):
            print("Composer/thread not visible")
            return 1

        scroll_composer_after_thread_check(page)
        before_blob, outbound_before = _thread_state(page)
        last_before = _last_outbound_text(page)
        print(f"Before: outbound={outbound_before} last_len={len(last_before)}")

        loc = prepare_composer_for_send(page) or _wait_for_composer(page)
        if not loc:
            print("Composer not found")
            return 1

        if not _populate_composer(page, loc, TEST_MESSAGE, prefer_js=True):
            print("Populate failed")
            return 1

        body = _composer_body(loc)
        print(f"Composer len after fill: {len(body)}")
        btn = _wait_for_send_enabled(page, timeout_sec=15)
        print(f"Send button ready: {bool(btn)}")

        if args.dry_run:
            print("Dry-run OK (composer filled, send check done)")
            context.close()
            return 0

        ok = send_message_in_composer(page, TEST_MESSAGE)
        after_blob, outbound_after = _thread_state(page)
        last_after = _last_outbound_text(page)
        print(f"After: outbound={outbound_after} sent={ok}")
        print(f"Marker in thread: {TEST_MARKER.lower() in after_blob}")
        print(f"Last outbound changed: {last_after != last_before}")
        context.close()
        return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
