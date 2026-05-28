#!/usr/bin/env python3
"""Debug LinkedIn login: screenshots at each step."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright

from config import environment as p2

SHOT_DIR = ROOT / "logs" / "linkedin" / "browser" / "login_debug"
SHOT_DIR.mkdir(parents=True, exist_ok=True)


def shot(page, name: str) -> Path:
    path = SHOT_DIR / f"{name}.png"
    page.screenshot(path=str(path), full_page=True)
    print(f"  screenshot: {path}")
    return path


def main() -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False, slow_mo=200)
        page = browser.new_page(viewport={"width": 1280, "height": 900})

        page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=60000)
        time.sleep(3)
        shot(page, "01_feed_initial")

        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=60000)
        time.sleep(2)
        shot(page, "02_login_page")

        # Dump visible buttons/links
        buttons = page.eval_on_selector_all(
            "button, a",
            """els => els.slice(0, 80).map(e => ({
                tag: e.tagName,
                text: (e.innerText || '').trim().slice(0, 80),
                aria: e.getAttribute('aria-label') || '',
                visible: !!(e.offsetParent)
            })).filter(x => x.text || x.aria)""",
        )
        print("Visible controls sample:", buttons[:15])

        inputs = page.eval_on_selector_all(
            "input",
            """els => els.map(e => ({
                type: e.type,
                name: e.name,
                id: e.id,
                autocomplete: e.autocomplete,
                visible: !!(e.offsetParent),
                hidden: e.hidden
            }))""",
        )
        print("Inputs:", inputs)

        # Try force fill email
        email_loc = page.locator("input[autocomplete='username'], #username, input[name='session_key']").first
        if email_loc.count():
            email_loc.fill(p2.LINKEDIN_EMAIL, force=True, timeout=5000)
            shot(page, "03_after_email_fill")
            time.sleep(1)

        # Click Continue if password not visible
        pwd = page.locator("input[autocomplete='current-password'], #password, input[name='session_password']").first
        if pwd.count() and not pwd.is_visible():
            for sel in ["button:has-text('Continue')", "button:has-text('Sign in')", "button[type='submit']"]:
                btn = page.locator(sel).first
                if btn.count() and btn.is_visible():
                    print(f"Clicking {sel}")
                    btn.click()
                    time.sleep(2)
                    shot(page, "04_after_continue")
                    break

        if pwd.count():
            pwd.fill(p2.LINKEDIN_PASSWORD, force=True, timeout=5000)
            shot(page, "05_after_password_fill")

        submit = page.locator("button[type='submit'], button:has-text('Sign in')").first
        if submit.count() and submit.is_visible():
            submit.click()
            time.sleep(5)
            shot(page, "06_after_submit")

        print(f"Final URL: {page.url}")
        time.sleep(25)
        shot(page, "07_after_wait")

        browser.close()


if __name__ == "__main__":
    main()
