#!/usr/bin/env python3
"""Screenshot LinkedIn search, generate messages, optional --send. See --help."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from linkedin.context import OutreachRun, build_run, navigate_search_page
from linkedin.filters import outreach_recruiters_only, outreach_skip_names, partition_outreach_filters
from linkedin.openai_helpers import generate_outreach_message
from linkedin.outreach_log import append_outreach_log, outreach_log_path, preload_seen_keys
from linkedin.name_utils import names_match_for_profile
from linkedin.send_message import resolve_profile_url_from_search, send_from_search_card
from linkedin.browser_session import login_linkedin, persistent_context, sleep
from linkedin.openai_vision import analyze_search_screenshot
from config import settings as config
from config import environment as p2

def _search_page_from_shot(filename: str) -> int:
    m = re.search(r"batch_p(\d+)_", filename) or re.search(r"page(\d+)_", filename)
    return int(m.group(1)) if m else 1


CARD_SELECTORS = [
    "div[data-chameleon-result-urn]",
    "li.reusable-search__result-container",
    "div[data-view-name='search-entity-result-universal-template']",
    "div.entity-result",
    "ul.reusable-search__entity-result-list > li",
    "main li:has(a[href*='/in/'])",
    ".search-results-container li:has(a[href*='/in/'])",
    "div.linked-area:has(a[href*='/in/'])",
]


def _extract_via_js(page: Page, max_cards: int = 20) -> list[dict]:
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
            let name = lines[0].replace(/[•·].*$/, '').trim();
            if (name.length < 2 || /^(message|connect|follow)$/i.test(name)) continue;
            const headline = lines.find((l, i) => i > 0 && l.length > 8) || lines[1] || '';
            const hasMessage = /\\bmessage\\b/i.test(text);
            const hasConnect = /\\bconnect\\b/i.test(text) || /\\binvite\\b/i.test(text);
            out.push({ name, headline, href, hasMessage, hasConnect });
            if (out.length >= maxCards) break;
        }
        return out;
    }""",
        max_cards,
    )
    return raw or []


def _card_boxes_via_js(page: Page, max_cards: int = 20) -> list[dict]:
    """Bounding boxes for people search rows when Playwright locators return 0."""
    boxes = page.evaluate(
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
            const el = card || a;
            const r = el.getBoundingClientRect();
            if (r.height < 40 || r.width < 80) continue;
            out.push({ x: r.x, y: r.y, width: r.width, height: r.height });
            if (out.length >= maxCards) break;
        }
        return out;
    }""",
        max_cards,
    )
    return boxes or []


def find_result_cards(page: Page):
    for sel in CARD_SELECTORS:
        loc = page.locator(sel)
        if loc.count() > 0:
            print(f"  Using card selector: {sel} ({loc.count()} cards)")
            return loc
    js_rows = _extract_via_js(page)
    if js_rows:
        print(f"  Using JS extraction ({len(js_rows)} profile rows)")
    loc = page.locator("main").locator("li").filter(has=page.locator("a[href*='/in/']"))
    print(f"  Fallback li cards: {loc.count()}")
    return loc


def _combined_clip(boxes: list[dict]) -> dict | None:
    if not boxes:
        return None
    pad = 12
    x = max(0, min(b["x"] for b in boxes) - pad)
    y = max(0, min(b["y"] for b in boxes) - pad)
    x2 = max(b["x"] + b["width"] for b in boxes) + pad
    y2 = max(b["y"] + b["height"] for b in boxes) + pad
    w, h = x2 - x, y2 - y
    if w < 50 or h < 50:
        return None
    return {"x": x, "y": y, "width": w, "height": h}


def _clamp_clip_to_viewport(page: Page, clip: dict) -> dict | None:
    vp = page.viewport_size
    if not vp:
        return clip
    max_w, max_h = vp["width"], vp["height"]
    x = max(0, min(clip["x"], max_w - 1))
    y = max(0, min(clip["y"], max_h - 1))
    w = min(clip["width"], max_w - x)
    h = min(clip["height"], max_h - y)
    if w < 50 or h < 50:
        return None
    return {"x": x, "y": y, "width": w, "height": h}


def _boxes_for_batch_after_scroll(page: Page, start: int, batch_size: int) -> list[dict]:
    """Scroll batch into view, then measure viewport-visible boxes."""
    boxes = page.evaluate(
        """({ start, batchSize }) => {
        const seen = new Set();
        const anchors = [];
        for (const a of document.querySelectorAll('main a[href*="/in/"]')) {
            const href = (a.href || '').split('?')[0].replace(/\\/$/, '');
            if (!href || seen.has(href) || href.includes('/company/')) continue;
            seen.add(href);
            anchors.push(a);
        }
        const batch = anchors.slice(start, start + batchSize);
        if (batch[0]) batch[0].scrollIntoView({ block: 'center', behavior: 'instant' });
        const vh = window.innerHeight;
        const out = [];
        for (const a of batch) {
            let card = a.closest('li') || a.closest('[data-chameleon-result-urn]');
            if (!card) {
                let p = a.parentElement;
                for (let i = 0; i < 8 && p; i++) {
                    if ((p.innerText || '').length > 80) { card = p; break; }
                    p = p.parentElement;
                }
            }
            const el = card || a;
            const r = el.getBoundingClientRect();
            if (r.height < 40 || r.width < 80 || r.bottom < 0 || r.top > vh) continue;
            out.push({ x: r.x, y: r.y, width: r.width, height: r.height });
        }
        return out;
    }""",
        {"start": start, "batchSize": batch_size},
    )
    return boxes or []


SCREENSHOT_TIMEOUT_MS = 45_000


def _safe_screenshot(
    page: Page,
    path: Path,
    clip: dict | None,
    *,
    full_page_fallback: bool = False,
) -> bool:
    """
    Save a search-results screenshot. Prefer clipped/viewport captures (fast).
    Full-page is optional and often times out on LinkedIn (font loading).
    """
    common = {"path": str(path), "timeout": SCREENSHOT_TIMEOUT_MS, "animations": "disabled"}

    clipped = _clamp_clip_to_viewport(page, clip) if clip else None
    if clipped:
        try:
            page.screenshot(clip=clipped, **common)
            return True
        except Exception as exc:
            print(f"  Clip failed ({exc}); trying viewport.")

    try:
        page.screenshot(**common)
        return True
    except Exception as exc:
        print(f"  Viewport screenshot failed ({exc})")

    try:
        main = page.locator("main").first
        if main.count():
            main.screenshot(path=str(path), timeout=20_000, animations="disabled")
            return True
    except Exception as exc:
        print(f"  Main panel screenshot failed ({exc})")

    if full_page_fallback:
        try:
            page.screenshot(
                path=str(path),
                full_page=True,
                timeout=SCREENSHOT_TIMEOUT_MS,
                animations="disabled",
            )
            return True
        except Exception as exc:
            print(f"  Full-page screenshot failed ({exc})")

    return False


def capture_one_search_page(
    page: Page,
    *,
    page_num: int,
    batch_size: int,
    output_dir: Path,
    batch_offset: int,
) -> tuple[list[Path], int]:
    """Screenshots for a single search results page. Returns (paths, next batch_offset)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    shots: list[Path] = []
    global_batch = batch_offset

    print(f"  Capturing page {page_num}")

    for _ in range(4):
        page.evaluate("window.scrollTo(0, document.body.scrollHeight * 0.35)")
        sleep(0.6, 1.2)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight * 0.7)")
        sleep(0.6, 1.2)
        page.evaluate("window.scrollTo(0, 0)")
        sleep(0.5, 1.0)

    cards = find_result_cards(page)
    total = cards.count()
    js_count = len(_extract_via_js(page)) if total == 0 else 0

    if total == 0 and js_count > 0:
        print(f"  Using JS scroll + clip batches ({js_count} profile rows).")
        for start in range(0, js_count, batch_size):
            end = min(start + batch_size, js_count)
            sleep(0.4, 0.8)
            batch_boxes = _boxes_for_batch_after_scroll(page, start, end - start)
            clip = _combined_clip(batch_boxes)
            global_batch += 1
            path = output_dir / f"batch_p{page_num}_{global_batch:02d}_rows{start + 1}-{end}.png"
            if _safe_screenshot(page, path, clip):
                print(f"  Saved {path.name} ({end - start} people)")
                shots.append(path)
            else:
                print(f"  Skipped {path.name} (screenshot failed)")
            sleep(0.8, 1.5)
        return shots, global_batch

    if total == 0:
        print("  No result cards found; saving viewport fallback screenshot.")
        path = output_dir / f"page{page_num}_full.png"
        if _safe_screenshot(page, path, None, full_page_fallback=True):
            shots.append(path)
        return shots, global_batch

    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        boxes = []
        for i in range(start, end):
            try:
                box = cards.nth(i).bounding_box()
                if box:
                    boxes.append(box)
            except Exception:
                pass
        clip = _combined_clip(boxes)
        global_batch += 1
        path = output_dir / f"batch_p{page_num}_{global_batch:02d}_rows{start + 1}-{end}.png"
        saved = False
        try:
            if clip:
                saved = _safe_screenshot(page, path, clip)
            else:
                cards.nth(start).screenshot(
                    path=str(path), timeout=SCREENSHOT_TIMEOUT_MS, animations="disabled"
                )
                saved = True
        except Exception:
            saved = _safe_screenshot(page, path, clip)
        if saved:
            print(f"  Saved {path.name} ({end - start} people)")
            shots.append(path)
        else:
            print(f"  Skipped {path.name} (screenshot failed)")
        sleep(0.8, 1.5)

    return shots, global_batch


def capture_search_batches(
    page: Page,
    *,
    pages: int,
    batch_size: int,
    output_dir: Path,
    search_url: str,
) -> list[Path]:
    """Legacy: capture all pages without sending."""
    all_shots: list[Path] = []
    batch_off = 0
    for page_num in range(1, pages + 1):
        if not navigate_search_page(page, search_url, page_num):
            break
        page_shots, batch_off = capture_one_search_page(
            page, page_num=page_num, batch_size=batch_size, output_dir=output_dir, batch_offset=batch_off
        )
        all_shots.extend(page_shots)
    return all_shots


def _person_key(person: dict) -> str:
    url = (person.get("profile_url") or "").split("?")[0].rstrip("/")
    if "/in/" in url:
        return url
    return (person.get("name") or "").strip().lower()


def _record_outreach_attempt(
    company: str,
    person: dict,
    status: str,
    reason: str,
) -> None:
    if not company:
        return
    append_outreach_log(
        company=company,
        name=person.get("name", ""),
        profile_url=person.get("profile_url", ""),
        headline=person.get("headline", ""),
        send_status=status,
        message_sent="Yes" if status == "sent" else "No",
        message_type=person.get("action", "message"),
        contact_type=person.get("contact_type", "") or person.get("message_source", ""),
        reason=reason,
    )


def send_people_on_page(
    page: Page,
    people: list[dict],
    *,
    base_search_url: str,
    page_num: int,
    max_sends: int,
    seen: set[str],
    output_dir: Path,
    company: str = "",
    role: str = "",
    force_send: bool = False,
    force_resend: bool = False,
    use_profile_vision: bool | None = None,
) -> int:
    """Send messages for one search page; skips duplicates already in seen."""
    if not people or max_sends <= 0:
        return 0
    if not navigate_search_page(page, base_search_url, page_num):
        return 0
    merge_profile_urls_from_page(page, people)

    sent = 0
    for person in people:
        if sent >= max_sends:
            break
        key = _person_key(person)
        if not key or key in seen:
            if key in seen:
                print(f"  Skip duplicate: {person.get('name')}")
                person["send_status"] = "skipped_duplicate"
            continue
        name = person.get("name", "")
        message = person.get("message", "")
        if not name or not message:
            continue
        from linkedin.name_utils import name_is_blocked

        blocked, block_reason = name_is_blocked(name)
        if blocked:
            print(f"  Skip blocked name: {name} ({block_reason})")
            person["send_status"] = "skipped_name"
            person["skip_reason"] = block_reason
            person["message_sent"] = "No"
            _record_outreach_attempt(company, person, "skipped_name", block_reason)
            continue
        profile_url = (person.get("profile_url") or "").strip()
        if not profile_url:
            profile_url = resolve_profile_url_from_search(page, name)
            if profile_url:
                person["profile_url"] = profile_url
        print(f"\nSending to {name} ({person.get('action', 'message')}, page {page_num})...")
        status, reason, msg_used = send_from_search_card(
            page,
            name,
            message,
            person.get("action", "message"),
            profile_url=profile_url,
            output_dir=output_dir,
            company=company,
            role=role,
            headline=person.get("headline", ""),
            bypass_thread_check=force_send,
            use_profile_vision=use_profile_vision,
            force_resend=force_resend,
        )
        if status == "skipped_profile":
            person["message_source"] = "profile_vision_skip"
        person["send_status"] = status
        person["open_path"] = "profile"
        if msg_used:
            person["message"] = msg_used
            person["message_source"] = "profile_vision"
        if reason:
            person["skip_reason"] = reason
        _record_outreach_attempt(company, person, status, reason)
        if status == "sent":
            person["message_sent"] = "Yes"
            seen.add(key)
            sent += 1
        else:
            person["message_sent"] = "No"

        navigate_search_page(page, base_search_url, page_num)
        sleep(2.0, 4.0)
        if status == "sent":
            sleep(
                p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS,
                p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS,
            )
    return sent


def extract_people_from_search_dom(
    page: Page, *, company: str, role: str = "", max_people: int = 15
) -> list[dict]:
    people: list[dict] = []
    seen_names: set[str] = set()
    for row in _extract_via_js(page, max_people * 3):
        name = row.get("name", "")
        key = name.lower()
        if not name or key in seen_names:
            continue
        seen_names.add(key)
        headline = row.get("headline", "")
        from linkedin.name_utils import name_is_blocked

        blocked, _ = name_is_blocked(name)
        if blocked:
            continue
        if outreach_recruiters_only() and headline:
            from linkedin.filters import headline_signals_recruiting

            if not headline_signals_recruiting(headline):
                continue
        has_message = row.get("hasMessage", True)
        has_connect = row.get("hasConnect", not has_message)
        first = name.split()[0] if name else "there"
        action = "message" if has_message else ("connect" if has_connect else "connect")
        people.append(
            {
                "name": name,
                "headline": headline,
                "profile_url": row.get("href", ""),
                "action": action,
                "message": generate_outreach_message(
                    message_type="main" if has_message else "connect",
                    first_name=first,
                    company=company,
                    role=role,
                    headline=headline,
                    resume_link=p2.RESUME_LINK or "",
                    use_openai=False,
                ),
                "message_sent": "No",
                "source": "dom",
            }
        )
    return people


def merge_profile_urls_from_page(page: Page, people: list[dict]) -> None:
    """Attach LinkedIn /in/ URLs from the open search page (vision often omits them)."""
    rows = _extract_via_js(page, 40)
    for person in people:
        if (person.get("profile_url") or "").strip():
            continue
        name = (person.get("name") or "").strip()
        if not name:
            continue
        for row in rows:
            href = (row.get("href") or "").strip()
            if not href:
                continue
            if names_match_for_profile(row.get("name", ""), name):
                person["profile_url"] = href
                break


def write_copy_paste_outputs(
    all_people: list[dict], output_dir: Path, *, company: str, role: str = ""
) -> None:
    md_path = output_dir / "messages_to_copy.md"
    json_path = output_dir / "messages.json"

    lines = [
        f"# {company} recruiter messages (copy-paste)",
        f"**Company:** {company}",
        f"**Role:** {role or '(from config)'}",
        f"Generated: {datetime.now().isoformat(timespec='seconds')}",
        f"Resume: {p2.RESUME_LINK or '(set RESUME_LINK in variables.env)'}",
        "",
    ]
    for i, person in enumerate(all_people, 1):
        lines.append(f"## {i}. {person['name']}")
        if person.get("headline"):
            lines.append(f"**Headline:** {person['headline']}")
        lines.append(f"**Action:** {person.get('action', 'message')}")
        if person.get("message_sent"):
            lines.append(f"**Sent:** {person['message_sent']}")
        lines.append("")
        lines.append("```")
        lines.append(person.get("message", ""))
        lines.append("```")
        lines.append("")
        lines.append("---")
        lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")
    json_path.write_text(json.dumps(all_people, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {md_path}")
    print(f"Wrote {json_path}")


def report_send_results(
    all_people: list[dict],
    output_dir: Path,
    *,
    max_sends: int,
) -> None:
    """Print and write sent vs failed counts for manual follow-up."""
    sent = [p for p in all_people if p.get("send_status") == "sent"]
    failed = [p for p in all_people if p.get("send_status") == "failed"]
    skipped_recent = [p for p in all_people if p.get("send_status") == "skipped_recent"]
    skipped_no_url = [p for p in all_people if p.get("send_status") == "skipped_no_url"]
    skipped_profile = [p for p in all_people if p.get("send_status") == "skipped_profile"]
    skipped_name = [p for p in all_people if p.get("send_status") == "skipped_name"]
    skipped_not_recruiter = [
        p for p in all_people if p.get("send_status") == "skipped_not_recruiter"
    ]
    skipped = [p for p in all_people if p.get("send_status") == "skipped_duplicate"]
    _terminal_skip = (
        "sent",
        "failed",
        "skipped_duplicate",
        "skipped_recent",
        "skipped_no_url",
        "skipped_profile",
        "skipped_name",
        "skipped_not_recruiter",
        "skipped_pending",
        "skipped_connect_only",
    )
    not_attempted = [
        p
        for p in all_people
        if p.get("message")
        and p.get("send_status") not in _terminal_skip
    ]

    def _line(person: dict) -> str:
        name = person.get("name", "?")
        url = person.get("profile_url", "")
        action = person.get("action", "message")
        base = f"- **{name}** ({action})"
        return f"{base} — {url}" if url else base

    print("\nSend summary")
    print("-" * 40)
    print(f"  Sent (passed):     {len(sent)}")
    print(f"  Failed:            {len(failed)}  ← send these manually")
    if skipped_recent:
        print(
            f"  Skipped (thread):  {len(skipped_recent)}  ← recent DM, duplicate, or recipient declined"
        )
    if skipped_no_url:
        print(f"  Skipped (no URL):  {len(skipped_no_url)}  ← missing profile link")
    if skipped_profile:
        print(f"  Skipped (profile): {len(skipped_profile)}  ← Open to Work / not a fit")
    if skipped_name:
        print(f"  Skipped (name):    {len(skipped_name)}  ← blocked name list")
    if skipped_not_recruiter:
        print(f"  Skipped (role):    {len(skipped_not_recruiter)}  ← not recruiting/talent headline")
    if skipped:
        print(f"  Skipped duplicate: {len(skipped)}")
    if not_attempted:
        print(f"  Not attempted:     {len(not_attempted)} (e.g. --max-sends={max_sends})")

    if sent:
        print("\nSent:")
        for p in sent:
            print(f"  ✓ {p.get('name', '?')}")

    if failed:
        print("\nFailed (use messages_to_copy.md):")
        for p in failed:
            url = p.get("profile_url", "")
            suffix = f" — {url}" if url else ""
            print(f"  ✗ {p.get('name', '?')}{suffix}")

    if skipped_recent:
        print("\nSkipped — messaged in last 7 days (vision check):")
        for p in skipped_recent:
            url = p.get("profile_url", "")
            suffix = f" — {url}" if url else ""
            print(f"  ⊘ {p.get('name', '?')}{suffix}")

    if not_attempted:
        print("\nNot attempted this run:")
        for p in not_attempted[:15]:
            print(f"  · {p.get('name', '?')}")
        if len(not_attempted) > 15:
            print(f"  … and {len(not_attempted) - 15} more in messages_to_copy.md")

    lines = [
        "# Send summary",
        f"Generated: {datetime.now().isoformat(timespec='seconds')}",
        "",
        f"| Sent | Failed | Skipped 7d | Profile skip | No URL | Skipped dup | Not attempted |",
        f"|---:|---:|---:|---:|---:|---:|---:|",
        f"| {len(sent)} | {len(failed)} | {len(skipped_recent)} | {len(skipped_profile)} | {len(skipped_no_url)} | {len(skipped)} | {len(not_attempted)} |",
        "",
    ]
    if sent:
        lines.extend(["## Sent (passed)", ""])
        lines.extend(_line(p) for p in sent)
        lines.append("")
    if failed:
        lines.extend(
            [
                "## Failed — send manually",
                "",
                "Copy each message from `messages_to_copy.md`.",
                "",
            ]
        )
        for i, p in enumerate(failed, 1):
            lines.append(f"### {i}. {p.get('name', '?')}")
            if p.get("profile_url"):
                lines.append(f"**Profile:** {p['profile_url']}")
            lines.append(f"**Action:** {p.get('action', 'message')}")
            lines.append("")
        lines.append("")
    if skipped_profile:
        lines.extend(
            [
                "## Skipped — profile check (Open to Work / not a fit)",
                "",
                "ChatGPT profile screenshot; see `profile_checks/`.",
                "",
            ]
        )
        for i, p in enumerate(skipped_profile, 1):
            lines.append(f"### {i}. {p.get('name', '?')}")
            if p.get("skip_reason"):
                lines.append(f"**Reason:** {p['skip_reason']}")
            if p.get("profile_url"):
                lines.append(f"**Profile:** {p['profile_url']}")
            lines.append("")
        lines.append("")
    if skipped_recent:
        lines.extend(
            [
                "## Skipped — recent message (within 7 days)",
                "",
                "ChatGPT thread screenshot check; no send needed.",
                "",
            ]
        )
        for i, p in enumerate(skipped_recent, 1):
            lines.append(f"### {i}. {p.get('name', '?')}")
            if p.get("profile_url"):
                lines.append(f"**Profile:** {p['profile_url']}")
            lines.append("")
        lines.append("")
    if not_attempted:
        lines.extend(["## Not attempted this run", ""])
        lines.extend(_line(p) for p in not_attempted)
        lines.append("")

    summary_path = output_dir / "send_summary.md"
    summary_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nWrote {summary_path}")


def send_generated_messages(
    page: Page,
    people: list[dict],
    *,
    base_search_url: str,
    max_sends: int,
    output_dir: Path | None = None,
    company: str = "",
    role: str = "",
) -> int:
    """Send on LinkedIn; visits each search results page that produced messages."""
    by_page: dict[int, list[dict]] = {}
    for person in people:
        pn = int(person.get("search_page") or _search_page_from_shot(person.get("screenshot", "")))
        by_page.setdefault(pn, []).append(person)

    sent = 0
    for page_num in sorted(by_page.keys()):
        if sent >= max_sends:
            break
        print(f"\n--- Send on search page {page_num} ({len(by_page[page_num])} people) ---")
        if not navigate_search_page(page, base_search_url, page_num):
            for person in by_page[page_num]:
                person["message_sent"] = "No"
            continue
        merge_profile_urls_from_page(page, by_page[page_num])

        for person in by_page[page_num]:
            if sent >= max_sends:
                print(f"\nReached --max-sends={max_sends}; stopping sends.")
                break
            name = person.get("name", "")
            action = person.get("action", "message")
            message = person.get("message", "")
            if not name or not message:
                continue
            profile_url = person.get("profile_url", "")
            print(f"\nSending to {name} ({action}, page {page_num})...")
            status, _reason, msg_used = send_from_search_card(
                page,
                name,
                message,
                action,
                profile_url=profile_url,
                output_dir=output_dir,
                company=company,
                role=role,
            )
            person["send_status"] = status
            if msg_used:
                person["message"] = msg_used
            if status == "sent":
                person["message_sent"] = "Yes"
                sent += 1
                sleep(
                    p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS,
                    p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS,
                )
            else:
                person["message_sent"] = "No"
    return sent


def _search_page_range(start_page: int, end_page: int) -> range:
    start = max(1, start_page)
    end = max(start, end_page)
    return range(start, end + 1)


def run(
    *,
    pages: int,
    start_page: int = 1,
    batch_size: int,
    debug_login: bool,
    do_send: bool,
    max_sends: int,
    screenshots_only: bool,
    use_vision: bool,
    otp: str | None,
    company: str | None = None,
    role: str | None = None,
    search_url: str | None = None,
    force_send: bool = False,
    force_resend: bool = False,
    use_profile_vision: bool | None = None,
) -> None:
    if use_vision and not screenshots_only and not p2.OPENAI_API_KEYS:
        print("ERROR: --use-vision requires OPENAI_API_KEY in variables.env.")
        return

    outreach: OutreachRun = build_run(company=company, role=role, search_url=search_url)
    output_dir = outreach.screenshot_msgs_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    mode = "vision+send" if use_vision else "DOM templates"
    start_page = max(1, start_page)
    print(f"Company: {outreach.company} | Role: {outreach.role} | Mode: {mode}")
    skip_names = outreach_skip_names()
    if skip_names:
        print(f"Skip names: {', '.join(skip_names)}")
    if outreach_recruiters_only():
        print("Recruiters only: yes (non-recruiting headlines filtered)")
    print(f"Search pages: {start_page}–{pages} (of {pages} max)")
    print(f"Logs: {output_dir}")
    log_path = outreach_log_path(outreach.company)
    print(f"Outreach log: {log_path}")

    all_people: list[dict] = []
    seen_keys: set[str] = preload_seen_keys(outreach.company) if do_send else set()
    total_sent = 0
    resume = p2.RESUME_LINK or ""

    with sync_playwright() as pw:
        context = persistent_context(pw)
        page = context.pages[0] if context.pages else context.new_page()

        if not login_linkedin(page, debug_shots=debug_login, otp=otp):
            context.close()
            return

        batch_off = 0
        for page_num in _search_page_range(start_page, pages):
            if do_send and total_sent >= max_sends:
                print(f"\nReached --max-sends={max_sends}; stopping.")
                break
            if not navigate_search_page(page, outreach.search_url, page_num):
                break

            print(f"\nPage {page_num}/{pages} (start={start_page})")
            page_shots, batch_off = capture_one_search_page(
                page,
                page_num=page_num,
                batch_size=batch_size,
                output_dir=output_dir,
                batch_offset=batch_off,
            )

            if screenshots_only:
                continue

            page_people: list[dict] = []
            if use_vision:
                for idx, shot_path in enumerate(page_shots, 1):
                    print(f"\nChatGPT vision: {shot_path.name}...")
                    try:
                        batch_people = analyze_search_screenshot(
                            shot_path,
                            batch_index=idx,
                            resume_link=resume,
                            company=outreach.company,
                            role=outreach.role,
                        )
                        for p in batch_people:
                            p["screenshot"] = shot_path.name
                            p["search_page"] = page_num
                            p["message_sent"] = "No"
                        print(f"  Vision: {len(batch_people)} — {[p['name'] for p in batch_people]}")
                        page_people.extend(batch_people)
                    except Exception as exc:
                        print(f"  Vision failed: {exc}")
            else:
                page_people = extract_people_from_search_dom(
                    page,
                    company=outreach.company,
                    role=outreach.role,
                    max_people=25,
                )
                for p in page_people:
                    p["search_page"] = page_num
                print(f"  DOM: {len(page_people)} people — {[p['name'] for p in page_people[:8]]}")

            merge_profile_urls_from_page(page, page_people)
            page_people, filtered_people = partition_outreach_filters(page_people)
            if filtered_people:
                print(
                    f"  Filtered out {len(filtered_people)} "
                    f"(blocked names / non-recruiter headlines)"
                )
            all_people.extend(page_people)
            all_people.extend(filtered_people)

            if do_send and page_people:
                remaining = max_sends - total_sent
                print(f"\n--- Send on page {page_num} (up to {remaining}) ---")
                n = send_people_on_page(
                    page,
                    page_people,
                    base_search_url=outreach.search_url,
                    page_num=page_num,
                    max_sends=remaining,
                    seen=seen_keys,
                    output_dir=output_dir,
                    company=outreach.company,
                    role=outreach.role,
                    force_send=force_send,
                    force_resend=force_resend,
                    use_profile_vision=use_profile_vision,
                )
                total_sent += n
                print(f"  Sent {n} on this page ({total_sent} total)")

        context.close()

    if screenshots_only:
        print(f"\nDone. Screenshots in {output_dir}")
        return

    if all_people:
        write_copy_paste_outputs(all_people, output_dir, company=outreach.company, role=outreach.role)
        print(f"\nDone. Output: {output_dir / 'messages_to_copy.md'}")
        if do_send:
            report_send_results(all_people, output_dir, max_sends=max_sends)
        else:
            print("Messages were NOT sent. Re-run with --send")
    else:
        print("No people found.")


def main() -> None:
    batch_default = getattr(
        config, "OUTREACH_SCREENSHOT_BATCH_SIZE", 5
    )
    parser = argparse.ArgumentParser(
        description="Screenshot LinkedIn search batches and generate copy-paste messages",
        epilog=(
            "With --send: steady typing (LINKEDIN_KEY_DELAY_MS); thread screenshot + ChatGPT "
            "skips if you messaged within OUTREACH_FOLLOWUP_DAYS (default 7)."
        ),
    )
    parser.add_argument(
        "--url",
        dest="search_url",
        default="",
        help="Optional one-off search URL (default: LINKEDIN_OUTREACH_SEARCH_URL in variables.env)",
    )
    parser.add_argument("--company", default="", help="Company name (Google, Stripe, Airbnb, ...)")
    parser.add_argument(
        "--role",
        default="",
        help="Role you're targeting (e.g. Software Engineering, ML Engineer); default from config",
    )
    parser.add_argument("--pages", type=int, default=config.LINKEDIN_OUTREACH_PAGES)
    parser.add_argument(
        "--start-page",
        type=int,
        default=getattr(p2, "LINKEDIN_OUTREACH_START_PAGE", 1),
        help="First search results page (default: LINKEDIN_OUTREACH_START_PAGE in variables.env)",
    )
    parser.add_argument("--batch-size", type=int, default=batch_default, help="People per screenshot")
    parser.add_argument("--debug-login", action="store_true", help="Save login step screenshots")
    parser.add_argument(
        "--screenshots-only",
        action="store_true",
        help="Only capture screenshots (no messages, no send)",
    )
    parser.add_argument(
        "--use-vision",
        action="store_true",
        help="Use ChatGPT vision per screenshot batch (default: DOM + templates, faster)",
    )
    parser.add_argument("--otp", type=str, default="", help="LinkedIn SMS verification code")
    parser.add_argument(
        "--send",
        action="store_true",
        help="E2E send phase: message/connect on LinkedIn after vision (required to actually send)",
    )
    parser.add_argument(
        "--max-sends",
        type=int,
        default=getattr(config, "LINKEDIN_OUTREACH_MAX_PER_SESSION", 10),
        help="Max messages sent per run with --send (default: LINKEDIN_OUTREACH_MAX_PER_SESSION)",
    )
    parser.add_argument(
        "--force-send",
        action="store_true",
        help="Skip thread vision check (send even if recently messaged)",
    )
    parser.add_argument(
        "--force-resend",
        action="store_true",
        help="Ignore linkedin_outreach_log.csv (re-contact people logged as sent)",
    )
    parser.add_argument(
        "--no-profile-vision",
        action="store_true",
        help="Do not screenshot profile for ChatGPT skip/personalize (use template message)",
    )
    args = parser.parse_args()
    run(
        pages=args.pages,
        start_page=args.start_page,
        batch_size=args.batch_size,
        debug_login=args.debug_login,
        do_send=args.send,
        max_sends=args.max_sends,
        screenshots_only=args.screenshots_only,
        use_vision=args.use_vision,
        otp=args.otp or None,
        company=args.company or None,
        role=args.role or None,
        search_url=args.search_url or None,
        force_send=args.force_send,
        force_resend=args.force_resend,
        use_profile_vision=False if args.no_profile_vision else None,
    )


if __name__ == "__main__":
    main()
