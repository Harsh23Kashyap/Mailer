"""Screenshot LinkedIn thread + ChatGPT vision: skip if you messaged within N days."""

from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page

from linkedin.message_composer import fixed_sleep
from linkedin.openai_helpers import thread_inbound_blocks_send, thread_looks_like_duplicate
from linkedin.browser_session import sleep
from linkedin.openai_vision import analyze_thread_for_recent_send
from config import settings as config
from config import environment as p2

THREAD_PANEL_SELECTORS = [
    "div.msg-overlay-conversation-bubble",
    "div.msg-conversation-container",
    "div.msg-s-message-list-container",
    "div.msg-s-message-list",
    "div[class*='msg-overlay']",
]

THREAD_MESSAGE_ITEM_SELECTORS = [
    "li.msg-s-message-list__event",
    ".msg-s-event-listitem",
    ".msg-s-message-group",
    "div.msg-s-event-listitem",
]

THREAD_READ_SELECTORS = [
    "div.msg-s-message-list-content",
    "div.msg-s-message-list",
    "div.msg-conversation-scrollable",
]

# skip_type values where we block without requiring a recent-outbound timestamp
THREAD_INBOUND_SKIP_TYPES = frozenset({
    "duplicate_outreach",
    "not_at_company",
    "not_associated",
    "wrong_contact",
    "recipient_declined",
    "do_not_contact",
    "conversation_closed",
})

THREAD_SCROLL_JS = """() => {
    const selectors = [
        'div.msg-s-message-list-content',
        'div.msg-s-message-list',
        'div.msg-conversation-scrollable',
        'div.msg-overlay-conversation-bubble div[class*="scroll"]',
    ];
    let el = null;
    for (const sel of selectors) {
        const found = document.querySelector(sel);
        if (found && found.scrollHeight > found.clientHeight + 30) {
            el = found;
            break;
        }
    }
    if (!el) {
        for (const node of document.querySelectorAll('[class*="message-list"]')) {
            if (node.scrollHeight > node.clientHeight + 30) {
                el = node;
                break;
            }
        }
    }
    if (!el) return false;
    for (let i = 0; i < 5; i++) {
        el.scrollTop = el.scrollHeight;
    }
    const nudge = 140;
    el.scrollTop = Math.max(0, el.scrollHeight - el.clientHeight - nudge);
    return true;
}"""


def _recent_send_days() -> int:
    return int(
        getattr(config, "OUTREACH_FOLLOWUP_DAYS", 7)
    )


def _slug(name: str) -> str:
    s = re.sub(r"[^\w]+", "_", (name or "unknown").strip()).strip("_")
    return (s[:40] or "unknown")


def scroll_thread_to_recent(page: Page) -> bool:
    """Scroll the DM panel so the newest messages are in view before read/screenshot."""
    try:
        scrolled = bool(page.evaluate(THREAD_SCROLL_JS))
    except Exception:
        scrolled = False
    if scrolled:
        fixed_sleep(0.6)
        try:
            page.evaluate(THREAD_SCROLL_JS)
        except Exception:
            pass
        fixed_sleep(0.4)
        print("   Scrolled thread to recent messages")
    return scrolled


def count_thread_messages(page: Page) -> int:
    n = 0
    for sel in THREAD_MESSAGE_ITEM_SELECTORS:
        try:
            n = max(n, page.locator(sel).count())
        except Exception:
            pass
    return n


def wait_for_thread_loaded(page: Page, timeout_sec: float = 10.0) -> bool:
    """Wait until message bubbles appear (avoids screenshotting a blank loading thread)."""
    scroll_thread_to_recent(page)
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if count_thread_messages(page) > 0:
            return True
        text = _read_thread_body_text(page)
        if len(text.strip()) > 120 and "start a conversation" not in text.lower():
            return True
        fixed_sleep(0.5)
    scroll_thread_to_recent(page)
    fixed_sleep(0.8)
    return count_thread_messages(page) > 0 or len(_read_thread_body_text(page).strip()) > 120


def _read_thread_body_text(page: Page) -> str:
    for sel in THREAD_READ_SELECTORS:
        loc = page.locator(sel).first
        if loc.count():
            try:
                return (loc.inner_text(timeout=3000) or "")[:4000]
            except Exception:
                pass
    return ""


def thread_is_empty(page: Page) -> bool:
    if count_thread_messages(page) > 0:
        return False
    text = _read_thread_body_text(page).strip().lower()
    if len(text) < 80:
        return True
    empty_phrases = (
        "start a conversation",
        "say hello",
        "no messages yet",
        "be the first",
    )
    return any(p in text for p in empty_phrases) or len(text) < 120


def read_message_thread(page: Page) -> str:
    scroll_thread_to_recent(page)
    return _read_thread_body_text(page)


def capture_thread_screenshot(page: Page, output_dir: Path, name: str) -> Path | None:
    """Save messaging thread panel PNG for vision check."""
    wait_for_thread_loaded(page)
    out = output_dir / "thread_checks"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = out / f"thread_{_slug(name)}_{stamp}.png"

    fixed_sleep(p2.LINKEDIN_COMPOSER_READY_SECONDS)

    for sel in THREAD_PANEL_SELECTORS:
        loc = page.locator(sel).first
        if not loc.count():
            continue
        try:
            loc.screenshot(path=str(path), timeout=8000)
            print(f"   Thread screenshot: {path.name}")
            return path
        except Exception:
            continue

    try:
        page.screenshot(path=str(path), full_page=False)
        print(f"   Thread screenshot (viewport fallback): {path.name}")
        return path
    except Exception as exc:
        print(f"   Thread screenshot failed: {exc}")
        return None


def _fallback_text_check(
    page: Page,
    *,
    name: str,
    company: str,
    role: str,
    days: int,
) -> tuple[bool, str]:
    """DOM text when vision unavailable."""
    text = read_message_thread(page)
    if len(text.strip()) < 40:
        return False, ""

    if thread_looks_like_duplicate(
        text,
        p2.RESUME_LINK or "",
        company=company,
        role=role,
    ):
        return True, "Duplicate outreach detected in thread (text fallback)"

    blocked, block_reason = thread_inbound_blocks_send(text, company=company)
    if blocked:
        return True, block_reason

    return False, ""


def _vision_thread_result(
    shot: Path,
    *,
    name: str,
    days: int,
    company: str,
    role: str,
) -> dict:
    return analyze_thread_for_recent_send(
        shot,
        recipient_name=name,
        days=days,
        company=company,
        role=role,
    )


def _trust_vision_skip(result: dict, *, days: int) -> bool:
    """Skip when vision confirms recent outbound or inbound blockers (decline, wrong company, etc.)."""
    if not result.get("skip"):
        return False

    confidence = str(result.get("confidence") or "low").lower()
    skip_type = str(result.get("skip_type") or "none").lower()
    reason_l = str(result.get("reason") or "").lower()
    if "empty" in reason_l and "thread" in reason_l:
        return False
    if skip_type == "unclear" or confidence == "low":
        return False

    if skip_type in THREAD_INBOUND_SKIP_TYPES:
        return confidence in ("high", "medium")

    if skip_type == "recent_outbound" or skip_type == "none":
        ago = result.get("last_outbound_days_ago")
        if ago is not None:
            try:
                if int(ago) > days:
                    return False
            except (TypeError, ValueError):
                pass
        elif confidence != "high":
            return False
        return True

    return confidence in ("high", "medium")


def _apply_vision_skip(result: dict, *, days: int) -> tuple[bool, str]:
    if not _trust_vision_skip(result, days=days):
        if result.get("skip"):
            print(
                "   Thread check: vision suggested skip but not confirmed "
                f"({result.get('reason') or 'low confidence'}); OK to send"
            )
        return False, ""
    skip_type = str(result.get("skip_type") or "").strip()
    reason = result.get("reason") or f"Thread check: {skip_type or 'do not send'}"
    ago = result.get("last_outbound_days_ago")
    if ago is not None and str(result.get("skip_type") or "") in (
        "recent_outbound",
        "none",
        "",
    ):
        reason = f"{reason} (~{ago}d ago)"
    if skip_type and skip_type not in reason.lower():
        reason = f"[{skip_type}] {reason}"
    print(f"   Skip: {reason}")
    return True, reason


def should_skip_recent_send(
    page: Page,
    *,
    name: str,
    output_dir: Path,
    company: str = "",
    role: str = "",
    days: int | None = None,
) -> tuple[bool, str]:
    """
    Returns (should_skip, reason).
    should_skip True → do not send; user already messaged within `days`.
    """
    days = days if days is not None else _recent_send_days()
    company = company or getattr(config, "LINKEDIN_OUTREACH_COMPANY", "")
    role = role or getattr(config, "LINKEDIN_OUTREACH_ROLE", "")

    wait_for_thread_loaded(page)
    if thread_is_empty(page):
        print("   No message history in thread; OK to send")
        return False, ""

    shot = capture_thread_screenshot(page, output_dir, name)
    if shot and p2.OPENAI_API_KEYS:
        try:
            print(f"   ChatGPT thread check ({days}d window)...")
            result = _vision_thread_result(
                shot, name=name, days=days, company=company, role=role
            )
            skip, reason = _apply_vision_skip(result, days=days)
            if skip:
                return True, reason

            if str(result.get("confidence") or "medium").lower() != "high":
                print("   Thread check uncertain; scrolling again for last messages...")
                scroll_thread_to_recent(page)
                fixed_sleep(0.5)
                if thread_is_empty(page):
                    print("   Empty thread on recheck; OK to send")
                    return False, ""
                shot2 = capture_thread_screenshot(page, output_dir, f"{name}_recheck")
                if shot2:
                    result2 = _vision_thread_result(
                        shot2, name=name, days=days, company=company, role=role
                    )
                    skip2, reason2 = _apply_vision_skip(result2, days=days)
                    if skip2:
                        return True, reason2

            print("   Thread check: OK to send")
            return False, ""
        except Exception as exc:
            print(f"   Vision thread check failed ({exc}); text fallback...")

    if not p2.OPENAI_API_KEYS:
        print("   No OPENAI_API_KEY; using text fallback for thread check...")
    return _fallback_text_check(page, name=name, company=company, role=role, days=days)


def dismiss_message_overlay(page: Page) -> None:
    """Close DM overlay without triggering 'discard message' when possible."""
    try:
        from linkedin.message_composer import _dismiss_discard_message_dialog

        _dismiss_discard_message_dialog(page, discard=True)
    except Exception:
        pass
    try:
        close = page.locator(
            'button[aria-label*="Close your conversation"], '
            'button.msg-overlay-bubble-header__control--close'
        ).first
        if close.count() and close.is_visible():
            close.click(timeout=3000)
            sleep(0.3, 0.6)
            return
    except Exception:
        pass
    try:
        page.keyboard.press("Escape")
        sleep(0.3, 0.6)
        from linkedin.message_composer import _dismiss_discard_message_dialog

        _dismiss_discard_message_dialog(page, discard=True)
    except Exception:
        pass
