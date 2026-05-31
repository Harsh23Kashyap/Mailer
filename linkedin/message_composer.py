"""Steady keyboard typing for LinkedIn message and connect-note composers."""

from __future__ import annotations

import time
from collections.abc import Callable

from playwright.sync_api import Locator, Page

from linkedin.browser_session import _sf, sleep
from config import settings as config
from config import environment as p2

# Prefer composer inside the open DM overlay (avoids hidden duplicates on page).
COMPOSER_OVERLAY_SCOPES = [
    "div.msg-overlay-conversation-bubble",
    "div.msg-overlay",
    "div.msg-conversation-container",
]

COMPOSER_SELECTORS = [
    "div.msg-form__contenteditable",
    "div.msg-form__msg-form-contenteditable",
    "div.msg-form div[contenteditable='true'][role='textbox']",
    "div[contenteditable='true'][role='textbox']",
    "div[contenteditable='true']",
]

CONNECT_DIALOG_SELECTORS = [
    "div[role='dialog']",
    "div.artdeco-modal",
    "div.send-invite",
]

CONNECT_TEXTAREA_SELECTORS = [
    "textarea[name='message']",
    "textarea#custom-message",
    "textarea.connect-button-send-invite__custom-message",
    "div[role='dialog'] textarea",
    "div.artdeco-modal textarea",
    "textarea",
]

CONNECT_NOTE_EDITABLE_SELECTORS = [
    "div[role='dialog'] div[contenteditable='true']",
    "div.artdeco-modal div[contenteditable='true']",
]

CONNECT_SEND_SELECTORS = [
    "button[aria-label*='Send invitation']",
    "button[aria-label*='Send without']",
    "button.artdeco-button--primary:has-text('Send')",
    "button:has-text('Send invitation')",
    "button:has-text('Send')",
]

SEND_BUTTON_SELECTORS = [
    "button.msg-form__send-button:not([disabled])",
    "button.msg-form__send-button",
    "form.msg-form button[type='submit']:not([disabled])",
    "div.msg-form__footer button.artdeco-button--primary:not([disabled])",
    "button[aria-label='Send']:not([disabled])",
    "button[aria-label*='Send message']:not([disabled])",
]

EXPAND_COMPOSER_SELECTORS = [
    'button[aria-label*="Maximize compose"]',
    'button:has-text("Maximize compose")',
]

# Prefer JS fill for DMs (keyboard loses focus after thread scroll; long messages are slow).
JS_TYPE_MIN_CHARS = 0


def fixed_sleep(seconds: float) -> None:
    delay = _sf(seconds)
    if delay >= 2.0:
        print(f"   Waiting {delay:.1f}s...")
    time.sleep(delay)


def _key_delay_ms(connect: bool = False) -> int:
    base = p2.LINKEDIN_CONNECT_KEY_DELAY_MS if connect else p2.LINKEDIN_KEY_DELAY_MS
    return max(5, int(base * float(getattr(config, "SLOW_FACTOR", 1.0))))


def _active_message_bubble(page: Page) -> Locator:
    """Active DM overlay (last = most recently opened). Avoids profile comment Send buttons."""
    loc = page.locator(
        "div.msg-overlay-conversation-bubble--is-active, div.msg-overlay-conversation-bubble"
    ).last
    if loc.count():
        return loc
    return page.locator("div.msg-overlay, div.msg-conversation-container").last


def _find_composer(page: Page) -> Locator | None:
    bubble = _active_message_bubble(page)
    if bubble.count():
        for sel in COMPOSER_SELECTORS:
            loc = bubble.locator(sel).first
            if not loc.count():
                continue
            try:
                if loc.is_visible():
                    return loc
            except Exception:
                return loc

    for scope in COMPOSER_OVERLAY_SCOPES:
        root = page.locator(scope).last
        if not root.count():
            continue
        for sel in COMPOSER_SELECTORS:
            loc = root.locator(sel).first
            if not loc.count():
                continue
            try:
                if loc.is_visible():
                    return loc
            except Exception:
                return loc
    return None


def _wait_for_composer(page: Page, timeout_sec: float = 12) -> Locator | None:
    deadline = time.time() + _sf(timeout_sec)
    while time.time() < deadline:
        loc = _find_composer(page)
        if loc:
            return loc
        time.sleep(_sf(0.4))
    return None


def _composer_body(loc: Locator) -> str:
    try:
        return str(
            loc.evaluate(
                "el => (el.innerText || el.textContent || '').trim()"
            )
            or ""
        )
    except Exception:
        return ""


def _focus_composer(page: Page, loc: Locator) -> None:
    try:
        loc.scroll_into_view_if_needed(timeout=4000)
    except Exception:
        pass
    try:
        loc.click(timeout=5000)
    except Exception:
        try:
            page.locator("div.msg-form__placeholder").first.click(timeout=3000)
        except Exception:
            pass
    fixed_sleep(0.35)
    try:
        loc.click(timeout=3000)
    except Exception:
        pass
    fixed_sleep(0.2)


def _clear_composer(loc: Locator, page: Page) -> None:
    try:
        loc.evaluate(
            """el => {
            el.focus();
            el.innerHTML = '';
            el.dispatchEvent(new InputEvent('input', { bubbles: true }));
        }"""
        )
    except Exception:
        try:
            loc.click(timeout=2000)
            page.keyboard.press("Meta+a")
            page.keyboard.press("Backspace")
        except Exception:
            pass
    fixed_sleep(0.15)


def _type_text(loc: Locator, page: Page, text: str, *, delay_ms: int) -> None:
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line:
            loc.press_sequentially(line, delay=delay_ms)
        if i < len(lines) - 1:
            page.keyboard.press("Shift+Enter")


def _set_composer_via_js(loc: Locator, text: str) -> bool:
    try:
        ok = loc.evaluate(
            """(el, body) => {
            el.focus();
            el.innerHTML = '';
            el.dispatchEvent(new InputEvent('input', { bubbles: true }));
            const inserted = document.execCommand('insertText', false, body);
            if (!inserted) {
                const lines = body.split('\\n');
                if (lines.length > 1) {
                    el.innerHTML = lines.map(l => '<p>' + l.replace(/</g, '') + '</p>').join('');
                } else {
                    el.innerText = body;
                }
            }
            el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText' }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            const form = el.closest('form.msg-form');
            if (form) form.dispatchEvent(new Event('input', { bubbles: true }));
            const t = (el.innerText || el.textContent || '').trim();
            return t.length >= Math.min(40, body.length / 4);
        }""",
            text,
        )
        return bool(ok)
    except Exception:
        return False


def _populate_composer(
    page: Page, loc: Locator, message: str, *, prefer_js: bool
) -> bool:
    _dismiss_discard_message_dialog(page, discard=False)
    _expand_composer_overlay(page)
    _focus_composer(page, loc)
    _clear_composer(loc, page)
    _focus_composer(page, loc)

    if prefer_js or len(message) >= JS_TYPE_MIN_CHARS:
        if _set_composer_via_js(loc, message):
            fixed_sleep(0.5)
            body = _composer_body(loc)
            if len(body) >= min(40, len(message) // 4) and _find_send_button(page):
                return True
            if len(body) >= min(40, len(message) // 4):
                print("   JS fill present but Send disabled; trying keyboard...")

    delay_ms = _key_delay_ms()
    try:
        _focus_composer(page, loc)
        _type_text(loc, page, message, delay_ms=delay_ms)
    except Exception as exc:
        print(f"   Keyboard typing failed ({exc}); trying JS fallback...")
        return _set_composer_via_js(loc, message)

    fixed_sleep(0.4)
    body = _composer_body(loc)
    if len(body) >= min(40, len(message) // 4):
        return True
    return _set_composer_via_js(loc, message)


def _dismiss_discard_message_dialog(page: Page, *, discard: bool = False) -> bool:
    """LinkedIn 'Leave? discard this message' — Cancel keeps draft, Discard allows navigation."""
    title = page.locator('div[role="dialog"]:has-text("discard this message")').first
    if not title.count():
        title = page.locator('div.artdeco-modal:has-text("discard this message")').first
    if not title.count():
        return False
    label = "Discard" if discard else "Cancel"
    btn = page.locator(f'div[role="dialog"] button:has-text("{label}")').first
    if not btn.count():
        btn = page.locator(f'button.artdeco-button--primary:has-text("{label}")').first
    try:
        if btn.count() and btn.is_visible():
            btn.click(timeout=3000)
            fixed_sleep(0.5)
            print(f"   Closed discard dialog ({label}).")
            return True
    except Exception:
        pass
    return False


def _dismiss_blocking_dialogs(page: Page) -> None:
    """Close Chromium 'Restore pages?' and LinkedIn discard modal."""
    _dismiss_discard_message_dialog(page, discard=False)
    for sel in (
        'div[role="dialog"] button:has-text("Cancel")',
        'div[role="dialog"] button:has-text("No thanks")',
        'div[role="dialog"] button[aria-label="Dismiss"]',
    ):
        try:
            btn = page.locator(sel).first
            if btn.count() and btn.is_visible():
                btn.click(timeout=1500)
                fixed_sleep(0.2)
                break
        except Exception:
            continue


def _expand_composer_overlay(page: Page) -> None:
    """Expand mini DM composer so contenteditable and Send are focusable."""
    bubble = _active_message_bubble(page)
    if not bubble.count():
        return
    for sel in EXPAND_COMPOSER_SELECTORS:
        btn = bubble.locator(sel).first
        if not btn.count():
            continue
        try:
            if btn.is_visible():
                btn.click(timeout=2500)
                fixed_sleep(0.35)
                return
        except Exception:
            continue


def _scroll_composer_footer_into_view(page: Page) -> None:
    try:
        page.evaluate(
            """() => {
            const bubble = document.querySelector(
                'div.msg-overlay-conversation-bubble--is-active, div.msg-overlay-conversation-bubble'
            );
            if (!bubble) return;
            const lists = bubble.querySelectorAll(
                'div.msg-s-message-list-content, div.msg-s-message-list'
            );
            lists.forEach(el => { el.scrollTop = el.scrollHeight; });
            const footer = bubble.querySelector('.msg-form__footer, form.msg-form');
            if (footer) footer.scrollIntoView({ block: 'end', inline: 'nearest' });
            const send = bubble.querySelector('button.msg-form__send-button');
            if (send) send.scrollIntoView({ block: 'center', inline: 'nearest' });
        }"""
        )
    except Exception:
        pass
    fixed_sleep(0.3)


def scroll_composer_after_thread_check(page: Page) -> None:
    """Thread screenshot scrolls up; restore composer + Send into view before fill."""
    _scroll_composer_footer_into_view(page)
    _expand_composer_overlay(page)
    fixed_sleep(0.35)


def _stabilize_message_overlay(page: Page) -> None:
    """Pin DM bubble to viewport so Send stays clickable on profile pages."""
    _dismiss_blocking_dialogs(page)
    try:
        page.evaluate("window.scrollTo(0, 0)")
        page.evaluate(
            """() => {
            const bubbles = document.querySelectorAll(
                'div.msg-overlay-conversation-bubble--is-active, div.msg-overlay-conversation-bubble'
            );
            const bubble = bubbles.length ? bubbles[bubbles.length - 1] : null;
            if (!bubble) return;
            bubble.style.setProperty('position', 'fixed', 'important');
            bubble.style.setProperty('bottom', '12px', 'important');
            bubble.style.setProperty('right', '20px', 'important');
            bubble.style.setProperty('z-index', '10000', 'important');
            bubble.style.setProperty('max-height', 'min(560px, 88vh)', 'important');
            const footer = bubble.querySelector('.msg-form__footer, .msg-form');
            if (footer) {
                footer.style.setProperty('visibility', 'visible', 'important');
                footer.style.setProperty('opacity', '1', 'important');
            }
        }"""
        )
    except Exception:
        pass
    _scroll_composer_footer_into_view(page)
    fixed_sleep(0.4)


def _prepare_page_for_overlay_send(page: Page) -> None:
    _stabilize_message_overlay(page)


def _scroll_overlay_footer_into_view(page: Page) -> None:
    _stabilize_message_overlay(page)


def _click_locator_center(page: Page, loc: Locator) -> bool:
    try:
        loc.scroll_into_view_if_needed(timeout=5000)
    except Exception:
        pass
    try:
        box = loc.bounding_box()
        if not box or box.get("width", 0) < 2:
            return False
        page.mouse.click(
            box["x"] + box["width"] / 2,
            box["y"] + box["height"] / 2,
        )
        return True
    except Exception:
        return False


def _send_via_enter(page: Page, loc: Locator) -> bool:
    try:
        _focus_composer(page, loc)
        page.keyboard.press("Enter")
        return True
    except Exception:
        return False


def _click_send_button_js(page: Page) -> bool:
    try:
        return bool(
            page.evaluate(
                """() => {
                const bubbles = document.querySelectorAll(
                    'div.msg-overlay-conversation-bubble--is-active, div.msg-overlay-conversation-bubble'
                );
                const bubble = bubbles.length ? bubbles[bubbles.length - 1] : null;
                const root = bubble || document;
                const btn = root.querySelector(
                    'button.msg-form__send-button:not([disabled]), form.msg-form button[type="submit"]:not([disabled]), button[aria-label="Send"]:not([disabled])'
                );
                if (!btn) return false;
                btn.scrollIntoView({ block: 'center', inline: 'nearest' });
                btn.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
                btn.click();
                return true;
            }"""
            )
        )
    except Exception:
        return False


def _messaging_thread_href(page: Page) -> str:
    for loc in (
        _active_message_bubble(page).locator('a[href*="/messaging/thread/"]').first,
        page.locator('main a[href*="/messaging/thread/"]').first,
        page.locator('a[href*="/messaging/thread/"]').first,
    ):
        if loc.count():
            href = (loc.get_attribute("href") or "").strip()
            if href:
                return href if href.startswith("http") else f"https://www.linkedin.com{href}"
    return ""


def _open_full_messaging_thread(page: Page) -> bool:
    """Open full messaging UI; confirm Discard so navigation is not blocked."""
    href = _messaging_thread_href(page)
    if not href:
        return False
    try:
        page.goto(href, wait_until="domcontentloaded", timeout=30000)
        fixed_sleep(1.0)
        if _dismiss_discard_message_dialog(page, discard=True):
            fixed_sleep(1.2)
        return "/messaging/" in page.url
    except Exception:
        return False


def _submit_msg_form_via_js(page: Page) -> bool:
    try:
        return bool(
            page.evaluate(
                """() => {
                const bubbles = document.querySelectorAll(
                    'div.msg-overlay-conversation-bubble--is-active, div.msg-overlay-conversation-bubble'
                );
                const bubble = bubbles.length ? bubbles[bubbles.length - 1] : null;
                const root = bubble || document;
                const btn = root.querySelector('button.msg-form__send-button:not([disabled])');
                if (btn) {
                    btn.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
                    return true;
                }
                const form = root.querySelector('form.msg-form');
                if (form) {
                    form.requestSubmit();
                    return true;
                }
                return false;
            }"""
            )
        )
    except Exception:
        return False


def _send_via_keyboard(page: Page, loc: Locator) -> bool:
    try:
        _focus_composer(page, loc)
        page.keyboard.press("Meta+Enter")
        return True
    except Exception:
        try:
            page.keyboard.press("Control+Enter")
            return True
        except Exception:
            return False


def _thread_state(page: Page) -> tuple[str, int]:
    """Lowercase outbound text blob and count of self message groups in active DM."""
    try:
        result = page.evaluate(
            """() => {
            const bubbles = document.querySelectorAll(
                'div.msg-overlay-conversation-bubble--is-active, div.msg-overlay-conversation-bubble'
            );
            const bubble = bubbles.length ? bubbles[bubbles.length - 1] : null;
            if (!bubble) return { blob: '', outbound: 0 };
            const outbound = bubble.querySelectorAll('.msg-s-message-group--self').length;
            const parts = bubble.querySelectorAll(
                '.msg-s-message-group--self, .msg-s-event-listitem--outbound, li.msg-s-message-list__event'
            );
            const chunks = [];
            parts.forEach(el => chunks.push((el.innerText || '')));
            const blob = (chunks.join(' ') || bubble.innerText || '').toLowerCase();
            return { blob, outbound };
        }"""
        )
        return str(result.get("blob") or ""), int(result.get("outbound") or 0)
    except Exception:
        return "", 0


def _verification_snippets(message: str) -> list[str]:
    """Distinctive substrings; ignore boilerplate already in old threads."""
    text = (message or "").strip()
    if not text:
        return []
    markers = (
        "end of july",
        "drive.google.com",
        "docs.google.com",
        "macos platform",
        "multi-agent ai",
        "fde paths",
        "i see you are",
        "talent acquisition",
        "quick to start",
        "software engineer ii at apple",
    )
    seen: set[str] = set()
    snippets: list[str] = []
    for line in text.splitlines():
        s = line.strip().lower()
        if len(s) < 28:
            continue
        if any(m in s for m in markers):
            key = s[:140]
            if key not in seen:
                seen.add(key)
                snippets.append(key)
    if not snippets and len(text) >= 60:
        tail = text[-120:].lower()
        if tail not in seen:
            snippets.append(tail)
    return snippets


def _new_snippet_appeared(
    snippets: list[str], thread_before: str, thread_after: str
) -> bool:
    for snippet in snippets:
        if snippet in thread_before:
            continue
        if snippet in thread_after:
            return True
    return False


def _needs_thread_proof(outbound_before: int, thread_before: str) -> bool:
    """Existing DM history: empty composer alone is not proof of send."""
    if outbound_before > 0:
        return True
    return len(thread_before.strip()) > 80


def _last_outbound_text(page: Page) -> str:
    try:
        return str(
            page.evaluate(
                """() => {
                const bubbles = document.querySelectorAll(
                    'div.msg-overlay-conversation-bubble--is-active, div.msg-overlay-conversation-bubble'
                );
                const bubble = bubbles.length ? bubbles[bubbles.length - 1] : null;
                if (!bubble) return '';
                const groups = bubble.querySelectorAll('.msg-s-message-group--self');
                if (!groups.length) return '';
                return (groups[groups.length - 1].innerText || '').toLowerCase();
            }"""
            )
            or ""
        )
    except Exception:
        return ""


def _last_outbound_changed(before: str, after: str) -> bool:
    if not after or after == before:
        return False
    return len(after) >= len(before) + 25


def _find_send_button(page: Page) -> Locator | None:
    bubble = _active_message_bubble(page)
    if bubble.count():
        for send_sel in SEND_BUTTON_SELECTORS:
            btn = bubble.locator(send_sel).first
            if not btn.count():
                continue
            try:
                if btn.is_visible() and btn.is_enabled():
                    return btn
            except Exception:
                return btn
    for scope in COMPOSER_OVERLAY_SCOPES:
        root = page.locator(scope).last
        if not root.count():
            continue
        for send_sel in SEND_BUTTON_SELECTORS:
            btn = root.locator(send_sel).first
            if not btn.count():
                continue
            try:
                if btn.is_visible() and btn.is_enabled():
                    return btn
            except Exception:
                return btn
    return None


def _wait_for_send_enabled(page: Page, timeout_sec: float = 18) -> Locator | None:
    deadline = time.time() + _sf(timeout_sec)
    while time.time() < deadline:
        btn = _find_send_button(page)
        if btn:
            return btn
        time.sleep(_sf(0.35))
    return None


def _try_send_action(page: Page, loc: Locator, btn: Locator, name: str) -> bool:
    """Run one send attempt (does not imply success)."""
    _stabilize_message_overlay(page)
    try:
        if name == "js-form":
            return _submit_msg_form_via_js(page)
        if name == "keyboard":
            return _send_via_keyboard(page, loc)
        if name == "mouse":
            return _click_locator_center(page, btn)
        if name == "force":
            btn.click(timeout=4000, force=True)
            return True
        if name == "js-btn":
            return _click_send_button_js(page)
        if name == "enter":
            return _send_via_enter(page, loc)
        btn.click(timeout=5000)
        return True
    except Exception:
        return False


def _verify_message_sent(
    page: Page,
    loc: Locator,
    message: str,
    *,
    composer_len_before: int,
    thread_before: str,
    outbound_before: int,
    last_outbound_before: str,
    timeout_sec: float = 12,
) -> bool:
    """New threads: composer clear is enough. Existing threads: need new outbound proof."""
    snippets = _verification_snippets(message)
    require_thread = _needs_thread_proof(outbound_before, thread_before)
    deadline = time.time() + _sf(timeout_sec)

    def _thread_proof(thread_after: str, outbound_after: int) -> bool:
        if outbound_after > outbound_before:
            return True
        if _new_snippet_appeared(snippets, thread_before, thread_after):
            return True
        last_after = _last_outbound_text(page)
        return _last_outbound_changed(last_outbound_before, last_after)

    while time.time() < deadline:
        thread_after, outbound_after = _thread_state(page)
        if _thread_proof(thread_after, outbound_after):
            return True

        body = _composer_body(loc)
        if not require_thread:
            if len(body) < 15:
                return True
            if composer_len_before > 60 and len(body) < max(
                15, int(composer_len_before * 0.15)
            ):
                return True

        time.sleep(_sf(0.35))
    return False


def _refill_composer_if_empty(
    page: Page, loc: Locator, message: str, *, composer_len_before: int
) -> None:
    if len(_composer_body(loc)) >= min(30, composer_len_before // 4):
        return
    print("   Composer empty after failed send; re-filling...")
    _focus_composer(page, loc)
    _set_composer_via_js(loc, message)
    fixed_sleep(0.5)


def _click_send(
    page: Page, loc: Locator, message: str, *, composer_len_before: int
) -> bool:
    _dismiss_discard_message_dialog(page, discard=False)
    _expand_composer_overlay(page)
    _scroll_composer_footer_into_view(page)
    thread_before, outbound_before = _thread_state(page)
    last_outbound_before = _last_outbound_text(page)
    if _needs_thread_proof(outbound_before, thread_before):
        print("   Existing thread: will require new outbound message to confirm send.")

    btn = _wait_for_send_enabled(page, timeout_sec=20)
    if not btn:
        print("   Send button not enabled after filling composer.")
        return False

    methods: tuple[tuple[str, Callable[[], bool]], ...] = (
        ("enter", lambda: _try_send_action(page, loc, btn, "enter")),
        ("js-btn", lambda: _try_send_action(page, loc, btn, "js-btn")),
        ("mouse", lambda: _try_send_action(page, loc, btn, "mouse")),
        ("force", lambda: _try_send_action(page, loc, btn, "force")),
        ("js-form", lambda: _try_send_action(page, loc, btn, "js-form")),
        ("keyboard", lambda: _try_send_action(page, loc, btn, "keyboard")),
    )

    for name, fn in methods:
        if not fn():
            print(f"   Send method {name} could not run.")
            continue
        fixed_sleep(1.2)
        if _verify_message_sent(
            page,
            loc,
            message,
            composer_len_before=composer_len_before,
            thread_before=thread_before,
            outbound_before=outbound_before,
            last_outbound_before=last_outbound_before,
            timeout_sec=10,
        ):
            print(f"   Send confirmed ({name}).")
            return True
        print(f"   Send via {name} did not clear composer or add outbound message.")
        _refill_composer_if_empty(
            page, loc, message, composer_len_before=composer_len_before
        )
        btn = _wait_for_send_enabled(page, timeout_sec=8) or btn

    print("   Send attempts did not confirm in thread/composer; re-filling and retrying...")
    _focus_composer(page, loc)
    if _set_composer_via_js(loc, message):
        fixed_sleep(0.5)
        btn = _wait_for_send_enabled(page, timeout_sec=10)
        if btn:
            for name, fn in (
                ("enter", lambda: _try_send_action(page, loc, btn, "enter")),
                ("js-btn", lambda: _try_send_action(page, loc, btn, "js-btn")),
                ("mouse", lambda: _try_send_action(page, loc, btn, "mouse")),
                ("force", lambda: _try_send_action(page, loc, btn, "force")),
                ("js-form", lambda: _try_send_action(page, loc, btn, "js-form")),
            ):
                if not fn():
                    print(f"   Send method {name} could not run (refill).")
                    continue
                fixed_sleep(1.2)
                if _verify_message_sent(
                        page,
                        loc,
                        message,
                        composer_len_before=composer_len_before,
                        thread_before=thread_before,
                        outbound_before=outbound_before,
                        last_outbound_before=last_outbound_before,
                        timeout_sec=10,
                    ):
                        print(f"   Send confirmed after refill ({name}).")
                        return True

    print("   Overlay send failed; trying full messaging page...")
    if _open_full_messaging_thread(page):
        _dismiss_discard_message_dialog(page, discard=False)
        _expand_composer_overlay(page)
        loc = _wait_for_composer(page, timeout_sec=12)
        if loc and _populate_composer(page, loc, message, prefer_js=True):
            fixed_sleep(0.6)
            body = len(_composer_body(loc))
            btn = _wait_for_send_enabled(page, timeout_sec=12)
            if btn:
                for name, fn in (
                    ("enter", lambda: _try_send_action(page, loc, btn, "enter")),
                    ("js-btn", lambda: _try_send_action(page, loc, btn, "js-btn")),
                    ("mouse", lambda: _try_send_action(page, loc, btn, "mouse")),
                ):
                    if not fn():
                        print(f"   Send method {name} could not run (full messaging).")
                        continue
                    fixed_sleep(1.2)
                    if _verify_message_sent(
                        page,
                        loc,
                        message,
                        composer_len_before=body,
                        thread_before=thread_before,
                        outbound_before=outbound_before,
                        last_outbound_before=last_outbound_before,
                        timeout_sec=12,
                    ):
                        print(f"   Send confirmed on full messaging ({name}).")
                        return True

    print("   Message still in composer after send attempts.")
    return False


def prepare_composer_for_send(page: Page) -> Locator | None:
    """Re-focus composer after thread screenshot/scroll."""
    scroll_composer_after_thread_check(page)
    _stabilize_message_overlay(page)
    _expand_composer_overlay(page)
    loc = _wait_for_composer(page, timeout_sec=8)
    if loc:
        _focus_composer(page, loc)
    return loc


def send_message_in_composer(page: Page, message: str, *, retry: bool = False) -> bool:
    """Type message and send. After thread checks, composer often needs re-focus."""
    fixed_sleep(p2.LINKEDIN_COMPOSER_READY_SECONDS)
    _expand_composer_overlay(page)
    loc = prepare_composer_for_send(page) or _wait_for_composer(page)
    if not loc:
        print("   Message composer not found.")
        return False

    prefer_js = True
    if not _populate_composer(page, loc, message, prefer_js=prefer_js):
        print("   Could not enter text in composer.")
        return False

    fixed_sleep(p2.LINKEDIN_AFTER_TYPE_SECONDS)
    _stabilize_message_overlay(page)
    body = _composer_body(loc)
    if len(body) < 30:
        print(f"   Composer empty after populate (len={len(body)}).")
        return False

    if not _wait_for_send_enabled(page, timeout_sec=12):
        print("   Send button stayed disabled after fill; retrying JS populate...")
        _set_composer_via_js(loc, message)
        fixed_sleep(0.6)
        if not _wait_for_send_enabled(page, timeout_sec=8):
            print("   Send still disabled.")
            return False

    if not _click_send(page, loc, message, composer_len_before=len(body)):
        print("   Send not verified (composer still has text or Send still enabled).")
        return False
    fixed_sleep(0.8)
    return True


def _connect_note_max_len() -> int:
    return int(getattr(config, "LINKEDIN_CONNECT_NOTE_MAX_LEN", 250))


def _profile_shows_pending(page: Page) -> bool:
    try:
        return bool(
            page.evaluate(
                """() => {
                const main = document.querySelector('main');
                if (!main) return false;
                const t = (main.innerText || '').toLowerCase();
                return t.includes('pending') && (t.includes('message') || t.includes('connect'));
            }"""
            )
        )
    except Exception:
        return False


def _connect_dialog(page: Page) -> Locator:
    for sel in CONNECT_DIALOG_SELECTORS:
        loc = page.locator(sel).last
        if loc.count():
            try:
                if loc.is_visible():
                    return loc
            except Exception:
                return loc
    return page.locator("div[role='dialog']").last


def _wait_for_connect_modal(page: Page, timeout_sec: float = 12.0) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if _profile_shows_pending(page):
            return True
        dlg = _connect_dialog(page)
        if dlg.count():
            try:
                if not dlg.is_visible():
                    time.sleep(0.25)
                    continue
                blob = (dlg.inner_text(timeout=2000) or "").lower()
                if any(
                    k in blob
                    for k in (
                        "add a note",
                        "send without",
                        "send invitation",
                        "personalize",
                        "invitation",
                        "connect",
                    )
                ):
                    return True
            except Exception:
                return True
        time.sleep(0.3)
    return _profile_shows_pending(page)


def _verify_connect_sent(page: Page, timeout_sec: float = 8.0) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if _profile_shows_pending(page):
            return True
        dlg = _connect_dialog(page)
        if not dlg.count():
            fixed_sleep(0.8)
            if _profile_shows_pending(page):
                return True
            return True
        try:
            if not dlg.is_visible():
                fixed_sleep(0.6)
                if _profile_shows_pending(page):
                    return True
                return True
        except Exception:
            return True
        time.sleep(0.35)
    return _profile_shows_pending(page)


def _click_button_in_dialog(page: Page, labels: tuple[str, ...], *, skip_without: bool = False) -> bool:
    dlg = _connect_dialog(page)
    root = dlg if dlg.count() else page

    for label in labels:
        for scope in (root, page):
            btn = scope.get_by_role("button", name=label, exact=False).first
            if not btn.count():
                btn = scope.locator(f"button:has-text('{label}')").first
            if not btn.count():
                continue
            try:
                if not btn.is_visible():
                    continue
                txt = (btn.inner_text(timeout=1000) or "").lower()
                if skip_without and "without" in txt:
                    continue
                btn.scroll_into_view_if_needed(timeout=3000)
                btn.click(timeout=6000)
                fixed_sleep(0.8)
                return True
            except Exception:
                try:
                    btn.click(force=True, timeout=4000)
                    fixed_sleep(0.8)
                    return True
                except Exception:
                    continue

    try:
        clicked = page.evaluate(
            """({ labels, skipWithout }) => {
            const dlg = document.querySelector('[role="dialog"], .artdeco-modal');
            const root = dlg || document;
            for (const b of root.querySelectorAll('button')) {
                const t = (b.innerText || '').trim();
                const aria = (b.getAttribute('aria-label') || '').trim();
                const blob = (t + ' ' + aria).toLowerCase();
                if (skipWithout && blob.includes('without')) continue;
                for (const label of labels) {
                    if (t === label || t.toLowerCase().includes(label.toLowerCase())
                        || aria.toLowerCase().includes(label.toLowerCase())) {
                        if (!b.disabled) { b.click(); return true; }
                    }
                }
            }
            return false;
        }""",
            {"labels": list(labels), "skipWithout": skip_without},
        )
        if clicked:
            fixed_sleep(0.8)
            return True
    except Exception:
        pass
    return False


def type_connect_note(page: Page, note: str, *, max_len: int | None = None) -> bool:
    """Type connection request note in the invite modal."""
    limit = max_len if max_len is not None else _connect_note_max_len()
    text = (note or "")[:limit]
    if not text:
        return False

    dlg = _connect_dialog(page)
    add_note = dlg.locator("button:has-text('Add a note')").first
    if add_note.count():
        try:
            add_note.click(timeout=3000)
            fixed_sleep(0.4)
        except Exception:
            pass

    ta: Locator | None = None
    search_roots = [dlg] if dlg.count() else []
    search_roots.append(page)
    for root in search_roots:
        for sel in CONNECT_TEXTAREA_SELECTORS:
            loc = root.locator(sel).first
            if loc.count():
                try:
                    if loc.is_visible():
                        ta = loc
                        break
                except Exception:
                    ta = loc
                    break
        if ta:
            break
        for sel in CONNECT_NOTE_EDITABLE_SELECTORS:
            loc = root.locator(sel).first
            if loc.count():
                try:
                    if loc.is_visible():
                        ta = loc
                        break
                except Exception:
                    ta = loc
                    break
        if ta:
            break

    if not ta:
        return False

    delay_ms = _key_delay_ms(connect=True)
    try:
        ta.click(timeout=4000)
        fixed_sleep(0.25)
        page.keyboard.press("Meta+a")
        page.keyboard.press("Backspace")
        ta.press_sequentially(text, delay=delay_ms)
    except Exception as exc:
        print(f"   Connect note typing failed ({exc}); trying fill...")
        try:
            ta.fill(text)
        except Exception:
            return False
    fixed_sleep(p2.LINKEDIN_AFTER_TYPE_SECONDS)
    return True


def send_connect_without_note(page: Page) -> bool:
    """Send connection invitation with no personalized note (scoped to modal)."""
    if _click_button_in_dialog(
        page,
        ("Send without a note", "Send without note"),
    ):
        if _verify_connect_sent(page):
            print("   Connect sent without note.")
            return True

    if _click_button_in_dialog(
        page,
        ("Send", "Send now", "Send invitation"),
        skip_without=True,
    ):
        if _verify_connect_sent(page):
            print("   Connect sent (modal Send).")
            return True

    print("   Connect modal: could not click Send / Send without a note.")
    return False


def _click_connect_send_with_note(page: Page) -> bool:
    if _click_button_in_dialog(
        page,
        ("Send", "Send now", "Send invitation"),
        skip_without=True,
    ):
        return _verify_connect_sent(page)
    return False


def send_connect_invitation(
    page: Page,
    note: str,
    *,
    max_len: int | None = None,
    fallback_without_note: bool = True,
) -> bool:
    """Type connect note and send; fall back to send without a note."""
    limit = max_len if max_len is not None else _connect_note_max_len()
    text = (note or "")[:limit].strip()

    if not _wait_for_connect_modal(page, timeout_sec=12):
        print("   Connect modal did not appear.")
        return _profile_shows_pending(page)

    if _profile_shows_pending(page):
        print("   Connect already pending.")
        return True

    sleep(p2.LINKEDIN_MODAL_WAIT_MIN, p2.LINKEDIN_MODAL_WAIT_MAX)

    if text and type_connect_note(page, text, max_len=limit):
        if _click_connect_send_with_note(page):
            print("   Connect sent with note.")
            return True
        print("   Send with note failed.")

    if not fallback_without_note:
        return False

    print("   Trying connect without note...")
    if send_connect_without_note(page):
        return True

    return _profile_shows_pending(page)
