"""Steady keyboard typing for LinkedIn message and connect-note composers."""

from __future__ import annotations

import time
from collections.abc import Callable

from playwright.sync_api import Locator, Page

from linkedin.browser_session import _sf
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

CONNECT_TEXTAREA_SELECTORS = [
    "textarea[name='message']",
    "textarea#custom-message",
    "textarea",
]

SEND_BUTTON_SELECTORS = [
    "button.msg-form__send-button:not([disabled])",
    "button.msg-form__send-button",
    "div.msg-form__footer button[type='submit']",
    "button[aria-label*='Send']",
    "button:has-text('Send')",
]

# Long AI messages: keyboard typing is slow and often loses focus after thread scroll.
JS_TYPE_MIN_CHARS = 250


def fixed_sleep(seconds: float) -> None:
    delay = _sf(seconds)
    if delay >= 2.0:
        print(f"   Waiting {delay:.1f}s...")
    time.sleep(delay)


def _key_delay_ms(connect: bool = False) -> int:
    base = p2.LINKEDIN_CONNECT_KEY_DELAY_MS if connect else p2.LINKEDIN_KEY_DELAY_MS
    return max(5, int(base * float(getattr(config, "SLOW_FACTOR", 1.0))))


def _find_composer(page: Page) -> Locator | None:
    for scope in COMPOSER_OVERLAY_SCOPES:
        root = page.locator(scope).first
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

    for sel in COMPOSER_SELECTORS:
        loc = page.locator(sel).first
        if loc.count():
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
        loc.evaluate(
            """(el, body) => {
            el.focus();
            const lines = body.split('\\n');
            if (lines.length > 1) {
                el.innerHTML = lines.map(l => '<p>' + l.replace(/</g, '') + '</p>').join('');
            } else {
                el.innerText = body;
            }
            el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText' }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
        }""",
            text,
        )
        return True
    except Exception:
        return False


def _populate_composer(
    page: Page, loc: Locator, message: str, *, prefer_js: bool
) -> bool:
    _focus_composer(page, loc)
    _clear_composer(loc, page)
    _focus_composer(page, loc)

    if prefer_js or len(message) >= JS_TYPE_MIN_CHARS:
        if _set_composer_via_js(loc, message):
            fixed_sleep(0.5)
            body = _composer_body(loc)
            if len(body) >= min(40, len(message) // 4):
                return True
        print("   JS composer fill incomplete; trying keyboard...")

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


def _prepare_page_for_overlay_send(page: Page) -> None:
    """Profile page scroll pushes the fixed DM footer outside Playwright's viewport."""
    try:
        page.evaluate("window.scrollTo(0, 0)")
    except Exception:
        pass
    fixed_sleep(0.25)


def _scroll_overlay_footer_into_view(page: Page) -> None:
    try:
        page.evaluate(
            """() => {
            window.scrollTo(0, 0);
            const bubble = document.querySelector('div.msg-overlay-conversation-bubble');
            if (!bubble) return;
            const scrollers = bubble.querySelectorAll(
                'div.msg-s-message-list-content, div.msg-conversation-scrollable, div[class*="scroll"]'
            );
            scrollers.forEach(el => { el.scrollTop = el.scrollHeight; });
            const form = bubble.querySelector('div.msg-form, form.msg-form');
            if (form) form.scrollIntoView({ block: 'end', inline: 'nearest' });
        }"""
        )
    except Exception:
        pass
    fixed_sleep(0.35)


def _click_locator_center(page: Page, loc: Locator) -> bool:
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


def _submit_msg_form_via_js(page: Page) -> bool:
    try:
        return bool(
            page.evaluate(
                """() => {
                const bubble = document.querySelector('div.msg-overlay-conversation-bubble');
                const root = bubble || document;
                const btn = root.querySelector('button.msg-form__send-button:not([disabled])');
                if (btn) { btn.click(); return true; }
                const form = root.querySelector('form.msg-form');
                if (form) { form.requestSubmit(); return true; }
                return false;
            }"""
            )
        )
    except Exception:
        return False


def _find_send_button(page: Page) -> Locator | None:
    for scope in COMPOSER_OVERLAY_SCOPES:
        root = page.locator(scope).first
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
    for send_sel in SEND_BUTTON_SELECTORS:
        btn = page.locator(send_sel).first
        if btn.count():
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


def _activate_send_button(page: Page, btn: Locator) -> bool:
    """Click Send inside the DM overlay; profile page scroll often hides the footer."""
    _prepare_page_for_overlay_send(page)
    _scroll_overlay_footer_into_view(page)

    def _force_click() -> bool:
        btn.click(timeout=4000, force=True)
        return True

    def _normal_click() -> bool:
        btn.click(timeout=5000)
        return True

    methods: tuple[tuple[str, Callable[[], bool]], ...] = (
        ("mouse", lambda: _click_locator_center(page, btn)),
        ("force", _force_click),
        ("js-btn", lambda: bool(btn.evaluate("el => { el.click(); return true; }"))),
        ("js-form", lambda: _submit_msg_form_via_js(page)),
        ("normal", _normal_click),
    )
    last_exc: Exception | None = None
    for _name, fn in methods:
        try:
            if fn():
                fixed_sleep(0.8)
                return True
        except Exception as exc:
            last_exc = exc
            continue
    if last_exc:
        print(f"   Send activation failed ({last_exc})")
    return False


def _verify_message_sent(
    page: Page,
    loc: Locator,
    message: str,
    *,
    composer_len_before: int,
    timeout_sec: float = 10,
) -> bool:
    """Confirm composer cleared — do not trust old thread text alone."""
    deadline = time.time() + _sf(timeout_sec)
    while time.time() < deadline:
        body = _composer_body(loc)
        if len(body) < 20:
            return True
        if composer_len_before > 80 and len(body) < composer_len_before * 0.25:
            return True

        btn = _find_send_button(page)
        if btn is None and composer_len_before > 80:
            try:
                disabled = page.locator(
                    "div.msg-overlay-conversation-bubble button.msg-form__send-button[disabled]"
                ).first
                if disabled.count() and len(body) < 30:
                    return True
            except Exception:
                pass

        time.sleep(_sf(0.4))
    return False


def _click_send(
    page: Page, loc: Locator, message: str, *, composer_len_before: int
) -> bool:
    btn = _wait_for_send_enabled(page, timeout_sec=16)
    if not btn:
        print("   Send button not enabled.")
        return False

    if not _activate_send_button(page, btn):
        return False

    if _verify_message_sent(page, loc, message, composer_len_before=composer_len_before):
        return True

    print("   Send click did not clear composer; retrying send...")
    _prepare_page_for_overlay_send(page)
    _focus_composer(page, loc)
    btn = _find_send_button(page)
    if btn and _activate_send_button(page, btn):
        fixed_sleep(0.6)
        return _verify_message_sent(
            page, loc, message, composer_len_before=composer_len_before, timeout_sec=8
        )

    print("   Message still in composer after send attempts.")
    return False


def prepare_composer_for_send(page: Page) -> Locator | None:
    """Re-focus composer after thread screenshot/scroll."""
    loc = _wait_for_composer(page, timeout_sec=8)
    if loc:
        _focus_composer(page, loc)
    return loc


def send_message_in_composer(page: Page, message: str, *, retry: bool = False) -> bool:
    """Type message and send. After thread checks, composer often needs re-focus."""
    fixed_sleep(p2.LINKEDIN_COMPOSER_READY_SECONDS)
    loc = prepare_composer_for_send(page) or _wait_for_composer(page)
    if not loc:
        print("   Message composer not found.")
        return False

    prefer_js = retry or len(message) >= JS_TYPE_MIN_CHARS
    if not _populate_composer(page, loc, message, prefer_js=prefer_js):
        print("   Could not enter text in composer.")
        return False

    fixed_sleep(p2.LINKEDIN_AFTER_TYPE_SECONDS)
    body = _composer_body(loc)
    if len(body) < 30:
        print(f"   Composer empty after populate (len={len(body)}).")
        return False

    _prepare_page_for_overlay_send(page)
    if not _click_send(page, loc, message, composer_len_before=len(body)):
        print("   Send not verified (composer still has text or Send still enabled).")
        return False
    fixed_sleep(0.8)
    return True


def type_connect_note(page: Page, note: str, *, max_len: int = 300) -> bool:
    """Type connection request note in modal textarea."""
    text = (note or "")[:max_len]
    ta = None
    for sel in CONNECT_TEXTAREA_SELECTORS:
        loc = page.locator(sel).first
        if loc.count():
            ta = loc
            break
    if not ta:
        return False

    delay_ms = _key_delay_ms(connect=True)
    try:
        ta.click(timeout=3000)
        fixed_sleep(0.2)
        page.keyboard.press("Meta+a")
        page.keyboard.press("Backspace")
        ta.press_sequentially(text, delay=delay_ms)
    except Exception as exc:
        print(f"   Connect note typing failed ({exc}); trying fill fallback...")
        try:
            ta.fill(text)
        except Exception:
            return False
    fixed_sleep(p2.LINKEDIN_AFTER_TYPE_SECONDS)
    return True
