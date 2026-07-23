"""Scrape LinkedIn messaging inbox conversation list."""

from __future__ import annotations

import re
import time
from typing import Any

from playwright.sync_api import Page

from linkedin.browser_session import sleep
from config import settings as config

MESSAGING_URL = "https://www.linkedin.com/messaging/"

INBOX_LIST_SELECTORS = [
    ".msg-conversations-container__conversations-list",
    "ul.msg-conversations-container__conversations-list",
    "[class*='conversations-list']",
]

SCROLL_INBOX_JS = """() => {
    const list = document.querySelector(
        '.msg-conversations-container__conversations-list, [class*="conversations-list"]'
    );
    if (!list) return false;
    const prev = list.scrollTop;
    list.scrollTop = list.scrollHeight;
    return list.scrollTop > prev;
}"""

EXTRACT_CONVERSATIONS_JS = """() => {
    const out = [];
    const seen = new Set();
    const list = document.querySelector(
        '.msg-conversations-container__conversations-list, [class*="conversations-list"]'
    );
    if (!list) return out;
    const items = list.querySelectorAll(
        'li.msg-conversation-listitem, li.msg-conversation-card'
    );
    const skipLine = /^(status is|select conversation|load more|conversation with)/i;
    const timeRe = /\\b\\d{1,2}:\\d{2}\\s*(am|pm)\\b/i;
    for (const li of items) {
        if (li.classList.contains('msg-conversation-card--occluded')) continue;
        const text = (li.innerText || '').trim();
        if (!text || /load more conversations/i.test(text)) continue;
        const profileA = li.querySelector('a[href*="/in/"]');
        let threadA = li.querySelector('a[href*="/messaging/thread/"]');
        if (!threadA) {
            for (const a of li.querySelectorAll('a[href]')) {
                if ((a.href || '').includes('/messaging/thread/')) {
                    threadA = a;
                    break;
                }
            }
        }
        const hrefProfile = profileA ? profileA.href.split('?')[0] : '';
        let hrefThread = threadA ? threadA.href.split('?')[0] : '';
        if (!hrefThread) {
            const urn = li.getAttribute('data-urn') || '';
            const m = urn.match(/msg_conversation:([^,]+)/);
            if (m) hrefThread = 'https://www.linkedin.com/messaging/thread/' + m[1] + '/';
        }
        const lines = text.split('\\n').map(s => s.trim()).filter(Boolean);
        let name = '';
        const h3 = li.querySelector('h3');
        if (h3 && h3.innerText) name = h3.innerText.trim();
        if (!name) {
            for (const line of lines) {
                if (skipLine.test(line)) continue;
                if (timeRe.test(line)) continue;
                if (/^you:/i.test(line)) continue;
                if (line.length >= 2 && line.length < 80) {
                    name = line;
                    break;
                }
            }
        }
        if (!name || name.length < 2) continue;
        const key = (hrefThread || hrefProfile || name).toLowerCase();
        if (seen.has(key)) continue;
        seen.add(key);
        let preview = '';
        let timeLabel = '';
        for (const line of lines) {
            if (timeRe.test(line)) timeLabel = line;
            if (/^you:/i.test(line)) preview = line;
        }
        if (!preview) {
            preview = lines.find(l => /^you:/i.test(l)) || (lines.length > 1 ? lines[1] : '');
        }
        const blob = text.toLowerCase();
        const youSent = /\\byou\\s*:/i.test(blob);
        out.push({
            name,
            preview,
            time_label: timeLabel,
            profile_url: hrefProfile,
            thread_url: hrefThread,
            last_from_me: youSent,
            raw_text: text.slice(0, 400),
        });
    }
    return out;
}"""


def parse_relative_days(label: str) -> int | None:
    """Best-effort parse of inbox time labels (2h, 3d, 1w, Jan 3).

    Clock-only labels (e.g. 2:30 PM) return None so eligibility uses thread/OpenAI,
    not a false \"0 days\" skip.
    """
    s = (label or "").strip().lower()
    if not s:
        return None
    m = re.search(r"(\d+)\s*h", s)
    if m:
        return None
    m = re.search(r"(\d+)\s*d", s)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*w", s)
    if m:
        return int(m.group(1)) * 7
    m = re.search(r"(\d+)\s*mo", s)
    if m:
        return int(m.group(1)) * 30
    if "yesterday" in s:
        return 1
    if "now" in s or "min" in s:
        return 0
    if re.search(r"\b\d{1,2}:\d{2}\s*(am|pm)\b", s):
        return None
    if re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", s):
        return 14
    return None


def inbox_days_confidently_too_recent(days: int | None, *, min_days: int) -> bool:
    """True only when the sidebar label clearly means activity < min_days."""
    if days is None or days == 0:
        return False
    return days < min_days


def sort_conversations_for_reengage(
    conversations: list[dict[str, Any]],
    *,
    min_days: int,
) -> list[dict[str, Any]]:
    """Oldest / unknown-age threads first; clearly recent sidebar labels last."""

    def key(conv: dict[str, Any]) -> tuple[int, int]:
        days = conv.get("last_activity_days_ago")
        if days is None:
            return (0, 0)
        if days >= min_days:
            return (1, -days)
        if inbox_days_confidently_too_recent(days, min_days=min_days):
            return (3, days)
        return (2, -days)

    return sorted(conversations, key=key)


def navigate_inbox(page: Page) -> bool:
    try:
        page.goto(MESSAGING_URL, wait_until="domcontentloaded", timeout=60000)
        sleep(2.0, 4.0)
        try:
            from linkedin.message_composer import _dismiss_discard_message_dialog

            _dismiss_discard_message_dialog(page, discard=True)
        except Exception:
            pass
        return "messaging" in page.url
    except Exception as exc:
        print(f"   Inbox navigation failed: {exc}")
        return False


def ensure_messaging_inbox(page: Page, *, force_reload: bool = False) -> bool:
    """Return to messaging with inbox list visible (avoid full reload when possible)."""
    if not force_reload:
        try:
            if page.locator(
                "li.msg-conversation-listitem, li.msg-conversation-card"
            ).count() > 0:
                return True
        except Exception:
            pass
        if "linkedin.com/messaging" in page.url:
            try:
                page.locator(
                    ".msg-conversations-container__conversations-list, "
                    "[class*='conversations-list']"
                ).first.wait_for(state="visible", timeout=8000)
                return True
            except Exception:
                pass
    return navigate_inbox(page)


def return_to_thread_or_inbox(page: Page, conv: dict[str, Any]) -> bool:
    """After profile visit, reopen the thread URL so the next contact can open reliably."""
    url = (conv.get("thread_url") or "").strip()
    if url and "/messaging/thread/" in url:
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            sleep(1.0, 2.5)
            save_thread_url_from_page(page, conv)
            return True
        except Exception:
            pass
    return navigate_inbox(page)


def scroll_inbox_toward_row(page: Page, row_index: int) -> None:
    try:
        page.evaluate(SCROLL_INBOX_TOWARD_ROW_JS, max(1, row_index))
        sleep(0.4, 0.8)
    except Exception:
        pass


SCROLL_INBOX_LOAD_THROUGH_ROW_JS = """(rowIndex) => {
    const list = document.querySelector(
        '.msg-conversations-container__conversations-list, [class*="conversations-list"]'
    );
    if (!list) return { ok: false, count: 0 };
    const target = Math.max(1, parseInt(rowIndex, 10) || 1);
    list.scrollTop = 0;
    let count = 0;
    let stagnant = 0;
    for (let i = 0; i < 120; i++) {
        count = list.querySelectorAll(
            'li.msg-conversation-listitem, li.msg-conversation-card'
        ).length;
        if (count >= target) return { ok: true, count };
        const prev = list.scrollTop;
        list.scrollTop += Math.max(200, list.clientHeight * 0.7);
        if (list.scrollTop <= prev) stagnant++;
        else stagnant = 0;
        if (stagnant > 4) break;
    }
    count = list.querySelectorAll(
        'li.msg-conversation-listitem, li.msg-conversation-card'
    ).length;
    const sample = list.querySelector('li.msg-conversation-listitem, li.msg-conversation-card');
    const h = sample ? Math.max(sample.offsetHeight, 56) : 72;
    list.scrollTop = Math.max(0, (target - 1) * h - Math.floor(list.clientHeight / 3));
    return { ok: count >= Math.min(target, count), count };
}"""


def scroll_inbox_to_load_through_row(page: Page, row_index: int) -> None:
    """Scroll inbox until virtualized list has rendered through row_index."""
    try:
        page.evaluate(SCROLL_INBOX_LOAD_THROUGH_ROW_JS, max(1, row_index))
        sleep(0.6, 1.2)
    except Exception:
        pass


def save_thread_url_from_page(page: Page, conv: dict[str, Any]) -> bool:
    """Persist thread URL after opening a conversation (for later reopen/send)."""
    url = page.url.split("?")[0]
    if "/messaging/thread/" in url:
        conv["thread_url"] = url
        return True
    try:
        from linkedin.message_composer import _messaging_thread_href

        href = _messaging_thread_href(page)
        if href:
            conv["thread_url"] = href.split("?")[0]
            return True
    except Exception:
        pass
    return False


SCROLL_INBOX_TOWARD_ROW_JS = """(rowIndex) => {
    const list = document.querySelector(
        '.msg-conversations-container__conversations-list, [class*="conversations-list"]'
    );
    if (!list) return false;
    const idx = Math.max(1, parseInt(rowIndex, 10) || 1);
    const sample = list.querySelector(
        'li.msg-conversation-listitem, li.msg-conversation-card'
    );
    const h = sample ? Math.max(sample.offsetHeight, 56) : 72;
    list.scrollTop = Math.max(0, (idx - 1) * h - Math.floor(list.clientHeight / 3));
    return true;
}"""

FIND_AND_OPEN_CONVERSATION_JS = """(args) => {
    const targetName = (args && args.name) || args || '';
    const hintIndex = (args && args.hintIndex) || 1;
    const norm = (s) => (s || '').toLowerCase().replace(/\\s+/g, ' ').trim();
    const stripDecor = (s) => norm(s).replace(/[^\\w\\s.'-]/g, ' ').replace(/\\s+/g, ' ').trim();
    const target = norm(targetName);
    const targetBare = stripDecor(targetName);
    if (!target) return { ok: false, reason: 'empty_name' };
    const list = document.querySelector(
        '.msg-conversations-container__conversations-list, [class*="conversations-list"]'
    );
    if (!list) return { ok: false, reason: 'no_list' };
    const items = () => list.querySelectorAll(
        'li.msg-conversation-listitem, li.msg-conversation-card'
    );
    const namesMatch = (rowName) => {
        if (!rowName) return false;
        const bare = stripDecor(rowName);
        return rowName === target || rowName.includes(target) || target.includes(rowName)
            || (targetBare.length >= 4 && bare.includes(targetBare))
            || (bare.length >= 4 && targetBare.includes(bare));
    };
    const tryFind = () => {
        for (const li of items()) {
            const h3 = li.querySelector('h3');
            const rowName = norm(h3 && h3.innerText);
            if (!namesMatch(rowName)) continue;
            li.scrollIntoView({ block: 'center', behavior: 'instant' });
            const hit = li.querySelector(
                '[role="button"], .msg-conversation-listitem__link, a[href*="/messaging/thread/"]'
            );
            (hit || li).click();
            return { ok: true };
        }
        return null;
    };
    list.scrollTop = 0;
    const idx = Math.max(1, parseInt(hintIndex, 10) || 1);
    const sample = list.querySelector(
        'li.msg-conversation-listitem, li.msg-conversation-card'
    );
    const h = sample ? Math.max(sample.offsetHeight, 56) : 72;
    list.scrollTop = Math.max(0, (idx - 1) * h - Math.floor(list.clientHeight / 3));
    const maxRounds = 100;
    for (let round = 0; round < maxRounds; round++) {
        const hit = tryFind();
        if (hit) return hit;
        const prev = list.scrollTop;
        list.scrollTop += Math.max(240, list.clientHeight * 0.75);
        if (list.scrollTop <= prev) break;
    }
    return { ok: false, reason: 'not_found' };
}"""


CLICK_LOAD_MORE_JS = """() => {
    const btn = document.querySelector(
        'button[aria-label*="Load more"], button.msg-conversations-container__load-more'
    ) || Array.from(document.querySelectorAll('button')).find(
        b => /load more conversations/i.test(b.innerText || '')
    );
    if (!btn) return false;
    btn.click();
    return true;
}"""


def click_load_more_conversations(page: Page, *, max_clicks: int = 30) -> int:
    clicks = 0
    for _ in range(max_clicks):
        try:
            if not page.evaluate(CLICK_LOAD_MORE_JS):
                break
        except Exception:
            break
        clicks += 1
        sleep(0.8, 1.5)
    return clicks


def scroll_inbox_list(page: Page, *, max_rounds: int = 40) -> int:
    rounds = 0
    for _ in range(max_rounds):
        try:
            scrolled = bool(page.evaluate(SCROLL_INBOX_JS))
        except Exception:
            scrolled = False
        if not scrolled:
            break
        rounds += 1
        sleep(0.5, 1.0)
    return rounds


def extract_inbox_conversations(page: Page) -> list[dict[str, Any]]:
    try:
        raw = page.evaluate(EXTRACT_CONVERSATIONS_JS) or []
    except Exception:
        raw = []
    out: list[dict[str, Any]] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()
        if not name:
            continue
        days = parse_relative_days(str(row.get("time_label") or ""))
        out.append(
            {
                "name": name,
                "preview": str(row.get("preview") or ""),
                "time_label": str(row.get("time_label") or ""),
                "profile_url": str(row.get("profile_url") or "").strip(),
                "thread_url": str(row.get("thread_url") or "").strip(),
                "last_from_me": bool(row.get("last_from_me")),
                "last_activity_days_ago": days,
                "raw_text": str(row.get("raw_text") or ""),
            }
        )
    return out


def crawl_inbox(
    page: Page,
    *,
    max_conversations: int | None = None,
    min_days: int | None = None,
) -> list[dict[str, Any]]:
    """Open messaging inbox, scroll deep, return deduped conversation rows."""
    limit = max_conversations or int(
        getattr(config, "REENGAGE_INBOX_MAX_CONVERSATIONS", 500)
    )
    if not navigate_inbox(page):
        return []

    for sel in INBOX_LIST_SELECTORS:
        try:
            page.wait_for_selector(sel, timeout=15000)
            break
        except Exception:
            continue

    deep = min_days is not None and min_days >= 7
    initial_scroll = 80 if deep else 40
    extract_passes = 10 if deep else 3
    scroll_per_pass = 25 if deep else 15

    print(
        f"   Scrolling inbox conversation list"
        f"{' (deep scan for 7d+ ghosted)' if deep else ''}..."
    )
    scroll_inbox_list(page, max_rounds=initial_scroll)
    load_clicks = click_load_more_conversations(page, max_clicks=40 if deep else 10)
    if load_clicks:
        print(f"   Loaded more conversations ({load_clicks} clicks)")
    sleep(1.0, 2.0)

    all_rows: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for _ in range(extract_passes):
        batch = extract_inbox_conversations(page)
        for row in batch:
            key = row.get("thread_url") or row.get("profile_url") or row.get("name", "")
            if key in seen_keys:
                continue
            seen_keys.add(key)
            row["linkedin_order"] = len(all_rows) + 1
            all_rows.append(row)
            if len(all_rows) >= limit:
                break
        if len(all_rows) >= limit:
            break
        scroll_inbox_list(page, max_rounds=scroll_per_pass)
        click_load_more_conversations(page, max_clicks=5)
        sleep(0.8, 1.5)

    print(f"   Inbox: {len(all_rows)} conversations extracted")
    print("   Processing in inbox scroll order (linkedin_order matches list position)")
    return all_rows[:limit]


RESOLVE_PROFILE_FROM_THREAD_JS = """() => {
    const selectors = [
        'a.msg-thread__link-to-profile[href*="/in/"]',
        'div.msg-conversation-header a[href*="/in/"]',
        'div.msg-overlay-conversation-bubble a[href*="/in/"]',
        'header.msg-overlay-bubble-header a[href*="/in/"]',
        'a[href*="/in/"][data-control-name*="profile"]',
    ];
    for (const sel of selectors) {
        const a = document.querySelector(sel);
        if (a && a.href && a.href.includes('/in/')) {
            return a.href.split('?')[0];
        }
    }
    for (const a of document.querySelectorAll('a[href*="/in/"]')) {
        const h = (a.href || '').split('?')[0];
        if (h.includes('/in/') && !h.includes('/company/')) return h;
    }
    return '';
}"""


def resolve_profile_url_from_thread(page: Page) -> str:
    """Profile /in/ URL from open messaging thread header."""
    try:
        url = page.evaluate(RESOLVE_PROFILE_FROM_THREAD_JS) or ""
        return str(url).strip()
    except Exception:
        return ""


def _open_via_inbox_click(page: Page, conv: dict[str, Any], *, reload_inbox: bool) -> bool:
    """Find conversation in sidebar by name (scroll-search)."""
    from linkedin.thread_history_check import wait_for_thread_loaded

    name = (conv.get("name") or "").strip()
    if not name:
        return False

    if reload_inbox:
        if not navigate_inbox(page):
            return False
    elif not ensure_messaging_inbox(page):
        if not navigate_inbox(page):
            return False

    hint = int(conv.get("linkedin_order") or conv.get("inbox_index") or 1)
    scroll_inbox_to_load_through_row(page, hint)
    scroll_inbox_toward_row(page, hint)

    try:
        result = page.evaluate(
            FIND_AND_OPEN_CONVERSATION_JS,
            {"name": name, "hintIndex": hint},
        )
    except Exception as exc:
        print(f"   Inbox click failed: {exc}")
        result = None

    opened = isinstance(result, dict) and result.get("ok")
    if not opened:
        opened = _open_conversation_playwright(page, name)
    if not opened:
        opened = open_conversation_via_search(page, name)
    if not opened:
        reason = (result or {}).get("reason", "not_found") if isinstance(result, dict) else "not_found"
        print(f"   Inbox open failed ({reason}) for {name[:50]}")
        return False

    sleep(1.5, 3.0)
    save_thread_url_from_page(page, conv)
    if wait_for_thread_loaded(page, timeout_sec=12.0):
        return True
    if conv.get("thread_url"):
        try:
            page.goto(conv["thread_url"], wait_until="domcontentloaded", timeout=45000)
            sleep(1.5, 3.0)
            return wait_for_thread_loaded(page, timeout_sec=12.0)
        except Exception:
            pass
    return False


def open_conversation_via_search(page: Page, name: str) -> bool:
    """Use LinkedIn 'Search messages' — reliable for deep inbox rows."""
    token = (name or "").strip()
    if len(token) < 2:
        return False
    try:
        if not ensure_messaging_inbox(page):
            navigate_inbox(page)
        box = page.locator(
            'input[placeholder*="Search messages"], input[aria-label*="Search messages"]'
        ).first
        if box.count() == 0:
            return False
        box.click(timeout=5000)
        box.fill("")
        sleep(0.3, 0.6)
        box.fill(token, timeout=5000)
        sleep(2.0, 3.0)
        first = token.split()[0] if token else token
        row = page.locator("li.msg-conversation-listitem, li.msg-conversation-card").filter(
            has=page.get_by_role("heading", name=re.compile(re.escape(first[:40]), re.I))
        )
        if row.count() == 0:
            row = page.get_by_role("listitem").filter(
                has_text=re.compile(re.escape(first[:30]), re.I)
            )
        if row.count() == 0:
            row = page.locator("[class*='msg-conversation']").filter(
                has_text=re.compile(re.escape(first[:30]), re.I)
            )
        if row.count() == 0:
            return False
        row.first.click(timeout=8000)
        sleep(1.5, 2.5)
        return True
    except Exception:
        return False


def _open_conversation_playwright(page: Page, name: str) -> bool:
    """Playwright fallback: click inbox row by heading text."""
    token = (name or "").strip().split()[0] if name else ""
    if len(token) < 2:
        return False
    try:
        list_box = page.locator(
            ".msg-conversations-container__conversations-list, "
            "[class*='conversations-list']"
        ).first
        if list_box.count() == 0:
            return False
        row = list_box.locator("li.msg-conversation-listitem, li.msg-conversation-card").filter(
            has=list_box.get_by_role("heading", name=re.compile(re.escape(token), re.I))
        )
        if row.count() == 0:
            return False
        row.first.scroll_into_view_if_needed(timeout=8000)
        row.first.click(timeout=8000)
        return True
    except Exception:
        return False


def open_conversation(page: Page, conv: dict[str, Any]) -> bool:
    """Open a thread from saved URL, else inbox scroll-search by name."""
    from linkedin.thread_history_check import wait_for_thread_loaded

    thread_url = (conv.get("thread_url") or "").strip()
    if thread_url:
        try:
            page.goto(thread_url, wait_until="domcontentloaded", timeout=45000)
            sleep(1.5, 3.0)
            if wait_for_thread_loaded(page, timeout_sec=12.0):
                save_thread_url_from_page(page, conv)
                return True
        except Exception:
            pass

    name = (conv.get("name") or "").strip()
    if name and open_conversation_via_search(page, name):
        save_thread_url_from_page(page, conv)
        if wait_for_thread_loaded(page, timeout_sec=12.0):
            return True

    if _open_via_inbox_click(page, conv, reload_inbox=False):
        return True
    return _open_via_inbox_click(page, conv, reload_inbox=True)
