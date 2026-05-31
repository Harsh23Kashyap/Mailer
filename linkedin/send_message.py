"""Send LinkedIn messages from search results — profile-first flow."""

from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page

from linkedin.message_composer import (
    COMPOSER_SELECTORS,
    prepare_composer_for_send,
    scroll_composer_after_thread_check,
    send_connect_invitation,
    send_message_in_composer,
)
from linkedin.browser_session import sleep
from linkedin.profile_vision import evaluate_profile_before_send
from linkedin.outreach_log import should_skip_from_log
from linkedin.name_utils import names_match_for_profile
from linkedin.thread_history_check import dismiss_message_overlay, should_skip_recent_send
from config import settings as config
from config import environment as p2

CARD_SELECTORS = [
    "li.reusable-search__result-container",
    "div[data-view-name='search-entity-result-universal-template']",
    "div.entity-result",
]

PROFILE_OPEN_JS = """() => {
    const main = document.querySelector('main');
    if (!main) return 'no_main';
    const text = (main.innerText || '').toLowerCase();
    if (text.includes('pending') && text.includes('message')) return 'pending';
    for (const b of main.querySelectorAll('button')) {
        const t = (b.innerText || '').trim();
        const aria = (b.getAttribute('aria-label') || '').toLowerCase();
        if (t === 'Message' || aria === 'message') return 'message';
        if (t === 'Connect' || aria === 'connect') return 'connect';
    }
    return 'none';
}"""

OPEN_MESSAGE_JS = """() => {
    const main = document.querySelector('main');
    if (!main) return false;
    for (const a of main.querySelectorAll('a[href*="messaging/compose"]')) {
        const h = a.getAttribute('href') || '';
        if (h.includes('profileUrn') && h.includes('recipient')) {
            a.click();
            return true;
        }
    }
    for (const b of main.querySelectorAll('button')) {
        const t = (b.innerText || '').trim();
        const aria = (b.getAttribute('aria-label') || '').toLowerCase();
        if (t === 'Message' || aria === 'message') {
            b.click();
            return true;
        }
    }
    for (const b of main.querySelectorAll('button')) {
        const t = (b.innerText || '').trim();
        const aria = (b.getAttribute('aria-label') || '').toLowerCase();
        if (t === 'More' || aria.includes('more actions')) {
            b.click();
            return 'more';
        }
    }
    return false;
}"""

OPEN_MESSAGE_FROM_MORE_JS = """() => {
    const main = document.querySelector('main');
    if (!main) return false;
    for (const el of main.querySelectorAll('div[role="button"], button, a, span')) {
        const t = (el.innerText || '').trim();
        if (t === 'Message') {
            el.click();
            return true;
        }
    }
    return false;
}"""

OPEN_CONNECT_JS = """() => {
    const main = document.querySelector('main');
    if (!main) return false;
    const clickConnect = () => {
        for (const b of main.querySelectorAll('button, a[role="button"]')) {
            const t = (b.innerText || '').trim();
            const aria = (b.getAttribute('aria-label') || '').toLowerCase();
            if (t === 'Connect' || aria === 'connect'
                || (aria.includes('invite') && aria.includes('connect'))) {
                b.click();
                return true;
            }
        }
        return false;
    };
    if (clickConnect()) return true;
    let hasFollow = false;
    for (const b of main.querySelectorAll('button')) {
        const t = (b.innerText || '').trim();
        if (t === 'Follow') hasFollow = true;
    }
    const openMore = () => {
        for (const b of main.querySelectorAll('button, button[aria-label]')) {
            const t = (b.innerText || '').trim();
            const aria = (b.getAttribute('aria-label') || '').toLowerCase();
            if (t === 'More' || aria.includes('more actions') || aria === 'more') {
                b.click();
                return true;
            }
        }
        return false;
    };
    if (hasFollow || !clickConnect()) {
        if (openMore()) return 'more';
    }
    return false;
}"""

OPEN_CONNECT_FROM_MORE_JS = """() => {
    const main = document.querySelector('main');
    if (!main) return false;
    for (const el of main.querySelectorAll('div[role="button"], button, a, span, li')) {
        const t = (el.innerText || '').trim();
        const aria = (el.getAttribute('aria-label') || '').toLowerCase();
        if (t === 'Connect' || aria === 'connect'
            || (aria.includes('invite') && aria.includes('connect'))) {
            el.click();
            return true;
        }
    }
    return false;
}"""


def _find_card_by_name(page: Page, name: str):
    first = (name or "").strip().split()[0]
    escaped = name.replace("\\", "\\\\").replace("'", "\\'")
    try:
        handle = page.evaluate_handle(
            f"""() => {{
            const target = '{escaped}'.toLowerCase();
            const first = '{first}'.toLowerCase();
            for (const a of document.querySelectorAll('main a[href*="/in/"]')) {{
                let card = a.closest('li') || a.closest('[data-chameleon-result-urn]');
                if (!card) {{
                    let p = a.parentElement;
                    for (let i = 0; i < 8 && p; i++) {{
                        if ((p.innerText || '').length > 80) {{ card = p; break; }}
                        p = p.parentElement;
                    }}
                }}
                const t = ((card || a).innerText || '').toLowerCase();
                if (t.includes(target) || t.startsWith(first)) return card || a;
            }}
            return null;
        }}"""
        )
        if handle and handle.as_element():
            return handle.as_element()
    except Exception:
        pass
    for sel in CARD_SELECTORS:
        cards = page.locator(sel)
        for i in range(cards.count()):
            card = cards.nth(i)
            try:
                text = card.inner_text(timeout=2000)
                if name.lower() in text.lower() or (first and first.lower() in text.lower()):
                    return card
            except Exception:
                continue
    return page.locator("main").filter(has_text=re.compile(re.escape(first), re.I)).first


def _wait_for_profile_shell(page: Page, timeout_sec: float = 12.0) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if page.locator("main").count():
            try:
                if page.locator("main").first.is_visible():
                    return True
            except Exception:
                return True
        time.sleep(0.25)
    return bool(page.locator("main").count())


def _profile_messaging_state(page: Page) -> str:
    try:
        return str(page.evaluate(PROFILE_OPEN_JS) or "none")
    except Exception:
        return "none"


def _composer_visible(page: Page) -> bool:
    for sel in COMPOSER_SELECTORS:
        loc = page.locator(sel).first
        if loc.count():
            try:
                if loc.is_visible():
                    return True
            except Exception:
                return True
    return bool(
        page.locator(
            "div.msg-overlay-conversation-bubble, div.msg-conversation-container"
        ).count()
    )


def _wait_for_composer_or_thread(page: Page, timeout_sec: float = 12.0) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if _composer_visible(page):
            return True
        time.sleep(0.35)
    return _composer_visible(page)


def open_message_on_profile(page: Page) -> bool:
    """Click Message on profile top card (not global nav). Handles More → Message."""
    try:
        page.evaluate("window.scrollTo(0, 0)")
        sleep(0.4, 0.8)
    except Exception:
        pass

    if not _wait_for_profile_shell(page):
        return False

    opened = page.evaluate(OPEN_MESSAGE_JS)
    if opened is True:
        sleep(0.5, 1.0)
        if _wait_for_composer_or_thread(page, timeout_sec=10):
            return True

    if opened == "more":
        sleep(0.4, 0.8)
        if page.evaluate(OPEN_MESSAGE_FROM_MORE_JS):
            sleep(0.5, 1.0)
            if _wait_for_composer_or_thread(page, timeout_sec=10):
                return True

    loc = page.locator('main a[href*="messaging/compose"][href*="profileUrn"]').first
    if loc.count():
        try:
            loc.click(force=True, timeout=8000)
            sleep(0.5, 1.0)
            if _wait_for_composer_or_thread(page, timeout_sec=10):
                return True
        except Exception:
            pass

    top_btn = page.locator("main").locator("button").filter(
        has_text=re.compile(r"^Message$", re.I)
    ).first
    if top_btn.count():
        try:
            top_btn.click(force=True, timeout=8000)
            sleep(0.5, 1.0)
            if _wait_for_composer_or_thread(page, timeout_sec=10):
                return True
        except Exception:
            pass

    return False


def open_connect_on_profile(page: Page) -> bool:
    """Click Connect on profile top card (not global nav). Handles More → Connect."""
    try:
        page.evaluate("window.scrollTo(0, 0)")
        sleep(0.4, 0.8)
    except Exception:
        pass

    if not _wait_for_profile_shell(page):
        return False

    opened = page.evaluate(OPEN_CONNECT_JS)
    if opened is True:
        sleep(0.5, 1.2)
        return True

    if opened == "more":
        sleep(0.4, 0.8)
        if page.evaluate(OPEN_CONNECT_FROM_MORE_JS):
            sleep(0.5, 1.2)
            return True

    more_btn = page.locator(
        'main button[aria-label*="More actions"], main button[aria-label*="more actions"]'
    ).first
    if more_btn.count():
        try:
            more_btn.click(force=True, timeout=5000)
            sleep(0.4, 0.8)
            if page.evaluate(OPEN_CONNECT_FROM_MORE_JS):
                sleep(0.5, 1.2)
                return True
        except Exception:
            pass

    for sel in (
        "main button:has-text('Connect')",
        "main a:has-text('Connect')",
        "main button[aria-label*='Invite'][aria-label*='connect']",
        "main button[aria-label='Connect']",
    ):
        loc = page.locator(sel).first
        if loc.count():
            try:
                loc.click(force=True, timeout=8000)
                sleep(0.5, 1.2)
                return True
            except Exception:
                continue
    return False


def _click_connect_on_profile(page: Page) -> bool:
    return open_connect_on_profile(page)


def _save_send_failure_screenshot(page: Page, output_dir: Path | None, name: str) -> None:
    if not output_dir:
        return
    out = output_dir / "send_failures"
    out.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^\w]+", "_", (name or "unknown").strip()).strip("_")[:40] or "unknown"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = out / f"fail_{slug}_{stamp}.png"
    try:
        page.screenshot(path=str(path), full_page=False)
        print(f"   Saved failure screenshot: {path.name}")
    except Exception as exc:
        print(f"   Could not save failure screenshot: {exc}")


def resolve_profile_url_from_search(page: Page, name: str) -> str:
    """Resolve /in/ URL from the current search results page (fuzzy name match)."""
    try:
        raw = page.evaluate(
            """(maxCards) => {
            const out = [];
            const seen = new Set();
            for (const a of document.querySelectorAll('main a[href*="/in/"]')) {
                const href = (a.href || '').split('?')[0].replace(/\\/$/, '');
                if (!href || seen.has(href) || href.includes('/company/')) continue;
                seen.add(href);
                let card = a.closest('li') || a.closest('[data-chameleon-result-urn]');
                if (!card) {
                    let p = a.parentElement;
                    for (let i = 0; i < 8 && p; i++) {
                        if ((p.innerText || '').length > 80) { card = p; break; }
                        p = p.parentElement;
                    }
                }
                const text = (card || a).innerText || '';
                const lines = text.split('\\n').map(s => s.trim()).filter(Boolean);
                if (!lines.length) continue;
                let n = lines[0].replace(/[•·].*$/, '').trim();
                if (n.length < 2) continue;
                out.push({ name: n, href });
                if (out.length >= maxCards) break;
            }
            return out;
        }""",
            40,
        )
    except Exception:
        return ""
    for row in raw or []:
        if names_match_for_profile(row.get("name", ""), name):
            return (row.get("href") or "").strip()
    return ""


def _goto_profile(page: Page, profile_url: str) -> bool:
    url = (profile_url or "").strip()
    if not url or "/in/" not in url:
        return False
    for attempt in range(2):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            sleep(p2.LINKEDIN_PAGE_BEFORE_SCROLL_MIN, p2.LINKEDIN_PAGE_BEFORE_SCROLL_MAX)
            if _wait_for_profile_shell(page):
                return True
        except Exception as exc:
            print(f"   Profile load attempt {attempt + 1} failed: {exc}")
            sleep(1.0, 2.0)
    return False


def send_from_search_card(
    page: Page,
    name: str,
    message: str,
    action: str,
    *,
    profile_url: str = "",
    output_dir: Path | None = None,
    company: str = "",
    role: str = "",
    headline: str = "",
    bypass_thread_check: bool = False,
    use_profile_vision: bool | None = None,
    force_resend: bool = False,
) -> tuple[str, str, str]:
    """
    Send connect note or message. Returns (send_status, reason, message_used).
    Profile-first; optional ChatGPT profile screenshot for skip/send + custom message.
    """
    action = (action or "message").lower()
    message_to_send = message
    if use_profile_vision is None:
        use_profile_vision = bool(getattr(config, "OUTREACH_USE_PROFILE_VISION", True))
    if action == "skip":
        print(f"   Skipped {name}")
        return "skipped", "", message_to_send

    url = (profile_url or "").strip()
    if not url:
        url = resolve_profile_url_from_search(page, name)
    if not url:
        if action == "connect":
            note = message_to_send[: int(getattr(config, "LINKEDIN_CONNECT_NOTE_MAX_LEN", 250))]
            if _click_action_on_card(page, name, "connect"):
                if send_connect_invitation(page, note, fallback_without_note=True):
                    print(f"   Connect request sent to {name} (search card)")
                    return "sent", "", note
            print(f"   Connect button not found for {name} (no profile URL)")
            return "failed", "Connect not found; no profile URL", note
        print(f"   Skipped {name}: no profile URL")
        return "skipped_no_url", "No profile URL from search extraction", message_to_send

    co = company or getattr(config, "LINKEDIN_OUTREACH_COMPANY", "")
    if co:
        skip_log, log_reason = should_skip_from_log(
            co, profile_url=url, name=name, force_resend=force_resend
        )
        if skip_log:
            print(f"   Skipped {name}: {log_reason}")
            return "skipped_logged", log_reason, message_to_send

    path_label = "Profile-first connect" if action == "connect" else "Profile-first"
    print(f"   {path_label}: {name}")
    if not _goto_profile(page, url):
        _save_send_failure_screenshot(page, output_dir, name)
        return "failed", "Could not load profile", message_to_send

    if use_profile_vision and output_dir and p2.OPENAI_API_KEYS:
        pv = evaluate_profile_before_send(
            page,
            name=name,
            output_dir=output_dir,
            company=company or getattr(config, "LINKEDIN_OUTREACH_COMPANY", ""),
            role=role or getattr(config, "LINKEDIN_OUTREACH_ROLE", ""),
            headline=headline,
            resume_link=p2.RESUME_LINK or "",
        )
        if pv.get("contact_type_detail"):
            print(f"   Role on profile: {pv['contact_type_detail']} ({pv.get('contact_type', '')})")
        if pv.get("personalization_hook"):
            print(f"   Personalization: {pv['personalization_hook'][:120]}")
        if not pv.get("send", True):
            reason = pv.get("skip_reason") or "Profile vision: do not send"
            print(f"   Skipped {name}: {reason}")
            return "skipped_profile", reason, message_to_send
        if pv.get("message"):
            message_to_send = pv["message"]
        if pv.get("action") in ("connect", "message"):
            action = pv["action"]

    state = _profile_messaging_state(page)
    if state == "pending":
        print(f"   Skipped {name}: connection pending")
        dismiss_message_overlay(page)
        return "skipped_pending", "Connection request pending", message_to_send

    if action == "connect":
        note = message_to_send[: int(getattr(config, "LINKEDIN_CONNECT_NOTE_MAX_LEN", 250))]
        if not open_connect_on_profile(page):
            print(f"   Connect on profile failed for {name} (try More menu / Follow layout)")
            _save_send_failure_screenshot(page, output_dir, name)
            return "failed", "Connect not available on profile", note
        sleep(0.8, 1.5)
        if send_connect_invitation(page, note, fallback_without_note=True):
            print(f"   Connect request sent to {name}")
            dismiss_message_overlay(page)
            return "sent", "", note
        if _profile_messaging_state(page) == "pending":
            print(f"   Connect pending for {name} (verified on profile)")
            dismiss_message_overlay(page)
            return "sent", "", note
        _save_send_failure_screenshot(page, output_dir, name)
        return "failed", "Connect send failed (note and without-note)", note

    if state == "connect" and not open_message_on_profile(page):
        print(f"   Only Connect available for {name}; use connect action")
        dismiss_message_overlay(page)
        return "skipped_connect_only", "Message not available; Connect only", message_to_send

    if not open_message_on_profile(page):
        _save_send_failure_screenshot(page, output_dir, name)
        print(f"   Message button not found on profile for {name}")
        return "failed", "Message button not found on profile", message_to_send

    if not _wait_for_composer_or_thread(page, timeout_sec=8):
        _save_send_failure_screenshot(page, output_dir, name)
        return "failed", "Composer did not open", message_to_send

    if output_dir and not bypass_thread_check:
        skip, reason = should_skip_recent_send(
            page,
            name=name,
            output_dir=output_dir,
            company=company,
            role=role,
        )
        if skip:
            note = reason or "Recent message in thread"
            print(f"   Skipped {name}: {note}")
            dismiss_message_overlay(page)
            return "skipped_recent", note, message_to_send
    elif bypass_thread_check:
        print("   Thread check bypassed (--force-send)")

    scroll_composer_after_thread_check(page)
    prepare_composer_for_send(page)
    if send_message_in_composer(page, message_to_send):
        print(f"   Message sent to {name}")
        dismiss_message_overlay(page)
        return "sent", "", message_to_send

    print(f"   Composer send failed for {name}; retrying once (JS fill + re-focus)...")
    sleep(0.8, 1.5)
    if send_message_in_composer(page, message_to_send, retry=True):
        print(f"   Message sent to {name} (retry)")
        dismiss_message_overlay(page)
        return "sent", "", message_to_send

    _save_send_failure_screenshot(page, output_dir, name)
    print(f"   Failed to send message to {name}")
    dismiss_message_overlay(page)
    return "failed", "Composer send failed", message_to_send


def _click_action_on_card(page: Page, name: str, action: str) -> bool:
    card = _find_card_by_name(page, name)
    label = action.strip().lower()
    if card:
        try:
            btn = card.locator("button").filter(
                has_text=re.compile(rf"^{re.escape(action)}$", re.I)
            ).first
            if btn.count():
                btn.click(force=True, timeout=5000)
                return True
        except Exception:
            pass
        if label == "connect":
            try:
                btn = card.locator(
                    "button[aria-label*='connect'], button[aria-label*='Invite']"
                ).first
                if btn.count():
                    btn.click(force=True, timeout=5000)
                    return True
            except Exception:
                pass
    return page.evaluate(
        """({ target, label }) => {
        const t = target.toLowerCase();
        const first = target.split(' ')[0].toLowerCase();
        const matchLabel = (txt, aria) => {
            const a = (aria || '').toLowerCase();
            if (txt === label) return true;
            if (label === 'connect' && (txt === 'connect' || a.includes('connect') || a.includes('invite'))) return true;
            return false;
        };
        for (const a of document.querySelectorAll('main a[href*="/in/"]')) {
            let card = a.closest('li') || a.closest('[data-chameleon-result-urn]');
            if (!card) continue;
            const text = (card.innerText || '').toLowerCase();
            if (!text.includes(t) && !text.startsWith(first)) continue;
            for (const el of card.querySelectorAll('button, a, [role="button"]')) {
                const txt = (el.innerText || '').trim().toLowerCase();
                const aria = el.getAttribute('aria-label') || '';
                if (matchLabel(txt, aria)) { el.click(); return true; }
            }
        }
        return false;
    }""",
        {"target": name, "label": label},
    )
