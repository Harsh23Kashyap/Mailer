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
        const threadA = li.querySelector('a[href*="/messaging/thread/"]');
        const hrefProfile = profileA ? profileA.href.split('?')[0] : '';
        const hrefThread = threadA ? threadA.href.split('?')[0] : '';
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
    """Best-effort parse of inbox time labels (2h, 3d, 1w, Jan 3)."""
    s = (label or "").strip().lower()
    if not s:
        return None
    m = re.search(r"(\d+)\s*h", s)
    if m:
        return 0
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
        return 0
    if re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", s):
        return 14
    return None


def navigate_inbox(page: Page) -> bool:
    try:
        page.goto(MESSAGING_URL, wait_until="domcontentloaded", timeout=60000)
        sleep(2.0, 4.0)
        return "messaging" in page.url
    except Exception as exc:
        print(f"   Inbox navigation failed: {exc}")
        return False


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
) -> list[dict[str, Any]]:
    """Open messaging inbox, scroll, return deduped conversation rows."""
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

    print("   Scrolling inbox conversation list...")
    scroll_inbox_list(page)
    sleep(1.0, 2.0)

    all_rows: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for _ in range(3):
        batch = extract_inbox_conversations(page)
        for row in batch:
            key = row.get("thread_url") or row.get("profile_url") or row.get("name", "")
            if key in seen_keys:
                continue
            seen_keys.add(key)
            all_rows.append(row)
            if len(all_rows) >= limit:
                break
        if len(all_rows) >= limit:
            break
        scroll_inbox_list(page, max_rounds=15)
        sleep(0.8, 1.5)

    print(f"   Inbox: {len(all_rows)} conversations extracted")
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


def open_conversation(page: Page, conv: dict[str, Any]) -> bool:
    """Open a thread from inbox by URL or list click."""
    thread_url = (conv.get("thread_url") or "").strip()
    if thread_url:
        try:
            page.goto(thread_url, wait_until="domcontentloaded", timeout=45000)
            sleep(1.5, 3.0)
            return True
        except Exception:
            pass

    name = (conv.get("name") or "").strip()
    escaped = name.replace("\\", "\\\\").replace("'", "\\'")
    try:
        clicked = page.evaluate(
            f"""() => {{
            const target = '{escaped}'.toLowerCase();
            const list = document.querySelector(
                '.msg-conversations-container__conversations-list, [class*="conversations-list"]'
            );
            if (!list) return false;
            for (const li of list.querySelectorAll(
                'li.msg-conversation-listitem, li.msg-conversation-card'
            )) {{
                if (li.classList.contains('msg-conversation-card--occluded')) continue;
                const h3 = li.querySelector('h3');
                const rowName = (h3 && h3.innerText || '').trim().toLowerCase();
                const t = (li.innerText || '').toLowerCase();
                if (rowName === target || t.includes(target)) {{
                    const hit = li.querySelector('[role="button"], .msg-conversation-listitem__link, li > div');
                    (hit || li).click();
                    return true;
                }}
            }}
            return false;
        }}"""
        )
        if clicked:
            sleep(1.5, 3.0)
            url = page.url.split("?")[0]
            if "/messaging/thread/" in url:
                conv["thread_url"] = url
            return True
    except Exception:
        pass
    return False
