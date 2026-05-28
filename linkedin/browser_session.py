"""Shared LinkedIn login and pacing for recruiter outreach scripts."""

from __future__ import annotations

import os
import random
import sys
import time
from pathlib import Path

from playwright.sync_api import BrowserContext, Page

from config import settings as config
from config import environment as p2

LOGIN_DEBUG_DIR = p2.LOGS_LINKEDIN_DIR / "browser" / "login_debug"


def _sf(seconds: float) -> float:
    return max(0.05, float(seconds) * float(getattr(config, "SLOW_FACTOR", 1.0)))


def sleep(min_sec: float, max_sec: float) -> None:
    delay = _sf(random.uniform(min_sec, max_sec))
    if delay >= 2.0:
        print(f"   Waiting {delay:.1f}s...")
    time.sleep(delay)


def screenshot(page: Page, name: str) -> Path:
    LOGIN_DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOGIN_DEBUG_DIR / f"{name}.png"
    page.screenshot(path=str(path), full_page=False)
    print(f"   screenshot: {path}")
    return path


def looks_logged_in(url: str) -> bool:
    if "linkedin.com/checkpoint" in url or "linkedin.com/challenge" in url:
        return False
    if "linkedin.com/login" in url:
        return False
    if any(x in url for x in ("linkedin.com/feed", "linkedin.com/mynetwork", "linkedin.com/search")):
        return True
    if "linkedin.com/in/" in url:
        return True
    return False


def wait_for_logged_in(page: Page, *, max_seconds: int = 90) -> bool:
    deadline = time.time() + max_seconds
    while time.time() < deadline:
        if looks_logged_in(page.url):
            return True
        time.sleep(2)
    return looks_logged_in(page.url)


def _field_has_value(page: Page, selectors: list[str]) -> bool:
    for sel in selectors:
        loc = page.locator(sel).first
        if not loc.count():
            continue
        try:
            val = loc.input_value(timeout=2000)
            if val and len(val.strip()) > 2:
                return True
        except Exception:
            pass
    return False


def _fill_field(page: Page, selectors: list[str], value: str) -> bool:
    for sel in selectors:
        loc = page.locator(sel).first
        if not loc.count():
            continue
        try:
            loc.click(timeout=5000)
            time.sleep(0.2)
            loc.fill("", timeout=3000)
            loc.fill(value, timeout=5000)
            if loc.input_value(timeout=2000).strip():
                return True
        except Exception:
            try:
                loc.click(force=True, timeout=3000)
                page.keyboard.press("Meta+a")
                page.keyboard.type(value, delay=p2.LINKEDIN_KEY_DELAY_MS)
                if loc.input_value(timeout=2000).strip():
                    return True
            except Exception:
                continue
    return False


def _submit_login(page: Page) -> None:
    for sel in [
        "button[type='submit']",
        "button:has-text('Sign in')",
        "button[aria-label='Sign in']",
    ]:
        btn = page.locator(sel).first
        if btn.count() and btn.is_visible():
            btn.click(timeout=8000)
            return
    page.get_by_role("button", name="Sign in").first.click(timeout=8000)


def is_verification_page(url: str) -> bool:
    return "checkpoint" in url or "challenge" in url


def submit_verification_code(page: Page, code: str) -> bool:
    """Enter LinkedIn SMS/security verification code."""
    code = (code or "").strip()
    if not code:
        return False
    print("  Submitting verification code...")
    try:
        page.get_by_role("textbox", name="Please enter the code here").fill(code, timeout=10000)
    except Exception:
        try:
            page.locator("input[type='text']").first.fill(code, timeout=10000)
        except Exception as exc:
            print(f"  Could not find OTP field: {exc}")
            return False
    try:
        page.get_by_role("button", name="Submit code").click(timeout=10000)
    except Exception:
        page.locator("button:has-text('Submit')").first.click(timeout=10000)
    sleep(3.0, 5.0)
    return looks_logged_in(page.url)


def fill_and_submit_login(page: Page) -> bool:
    """Fill LinkedIn login form (role-based selectors — matches live linkedin.com/login UI)."""
    try:
        page.get_by_role("textbox", name="Email or phone").fill(p2.LINKEDIN_EMAIL, timeout=15000)
        page.get_by_role("textbox", name="Password").fill(p2.LINKEDIN_PASSWORD, timeout=15000)
        page.get_by_role("button", name="Sign in", exact=True).click(timeout=10000)
        sleep(2.0, 4.0)
        return True
    except Exception:
        pass

    # Fallbacks for older login markup
    email_selectors = [
        "input[autocomplete='username']",
        "input[type='email']",
        "#username",
    ]
    password_selectors = [
        "input[autocomplete='current-password']",
        "input[type='password']",
        "#password",
    ]
    if not _fill_field(page, email_selectors, p2.LINKEDIN_EMAIL):
        print("  Could not fill email field.")
        return False
    if not _fill_field(page, password_selectors, p2.LINKEDIN_PASSWORD):
        print("  Could not fill password field.")
        return False
    _submit_login(page)
    return True


def _resolve_otp(otp: str | None) -> str:
    if otp and otp.strip():
        return otp.strip()
    env = (os.environ.get("LINKEDIN_OTP") or "").strip()
    if env:
        return env
    if sys.stdin.isatty():
        try:
            return input("\nEnter LinkedIn SMS OTP: ").strip()
        except EOFError:
            pass
    return ""


def login_linkedin(page: Page, *, debug_shots: bool = False, otp: str | None = None) -> bool:
    if not p2.LINKEDIN_EMAIL or not p2.LINKEDIN_PASSWORD:
        print("Missing LINKEDIN_EMAIL or LINKEDIN_PASSWORD in variables.env")
        return False

    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=60000)
    sleep(2.0, 3.0)
    if debug_shots:
        screenshot(page, "01_feed_initial")
    if looks_logged_in(page.url):
        print("Already logged in to LinkedIn.")
        return True

    page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=60000)
    sleep(2.0, 3.0)
    if debug_shots:
        screenshot(page, "02_login_page")

    filled = fill_and_submit_login(page)
    if debug_shots:
        screenshot(page, "03_after_submit" if filled else "03_fill_failed")

    if not filled:
        print("Auto-fill failed — complete login manually in the browser.")

    sleep(2.0, 4.0)

    if is_verification_page(page.url) and otp:
        submit_verification_code(page, otp.strip())
    elif is_verification_page(page.url) and (os.environ.get("LINKEDIN_OTP") or "").strip():
        submit_verification_code(page, os.environ["LINKEDIN_OTP"].strip())

    if looks_logged_in(page.url):
        print("LinkedIn login successful.")
        return True

    # 20s: finish login + OTP in the Playwright browser window
    manual_wait = 20
    print(f"\n*** Finish login in the browser ({manual_wait}s) — sign in + OTP if asked ***")
    for i in range(manual_wait, 0, -1):
        if looks_logged_in(page.url):
            print(f"\n  Logged in ({manual_wait - i}s).")
            if debug_shots:
                screenshot(page, "04_logged_in")
            return True
        print(f"  {i}s...", flush=True)
        time.sleep(1)

    if debug_shots:
        screenshot(page, "04_login_failed")
    print(f"Login not completed in {manual_wait}s (url={page.url}).")
    return False


def persistent_context(pw, profile_dir: Path | None = None) -> BrowserContext:
    profile_dir = profile_dir or (
        p2.LOGS_LINKEDIN_DIR / "browser" / "playwright_profile"
    )
    profile_dir.mkdir(parents=True, exist_ok=True)
    return pw.chromium.launch_persistent_context(
        user_data_dir=str(profile_dir),
        headless=False,
        viewport={"width": 1280, "height": 900},
        slow_mo=50,
    )
