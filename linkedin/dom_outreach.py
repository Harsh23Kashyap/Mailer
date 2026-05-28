#!/usr/bin/env python3
"""
LinkedIn DOM recruiter outreach (Playwright + OpenAI).

  python3.11 linkedin_dom_outreach.py --company Google --pages 3
  python3.11 linkedin_screenshot_outreach.py --company Microsoft --pages 3 --send

Credentials: variables.env. Templates: config/templates/
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from playwright.sync_api import Page, sync_playwright

from linkedin.context import OutreachRun, build_run, navigate_search_page
from linkedin.openai_helpers import (
    generate_outreach_message,
    thread_has_followup,
    thread_looks_like_duplicate,
)
from linkedin.message_composer import send_message_in_composer, type_connect_note
from linkedin.browser_session import login_linkedin, persistent_context, sleep as _linkedin_sleep
from linkedin.thread_history_check import (
    dismiss_message_overlay,
    read_message_thread,
    should_skip_recent_send,
)
from config import settings as config
from config import environment as p2

OUTREACH_COLUMNS = [
    "name",
    "profile_url",
    "company_confirmed",
    "recruiter_confirmed",
    "message_sent",
    "message_type",
    "reason_skipped",
    "date_contacted",
]

_active_run: OutreachRun | None = None


def _sf(seconds: float) -> float:
    return max(0.05, float(seconds) * float(getattr(config, "SLOW_FACTOR", 1.0)))


def _sleep(min_sec: float, max_sec: float) -> None:
    _linkedin_sleep(min_sec, max_sec)


def _first_name(full_name: str) -> str:
    parts = (full_name or "").strip().split()
    return parts[0] if parts else "there"


def _normalize_profile_url(url: str) -> str:
    url = (url or "").split("?")[0].rstrip("/")
    m = re.search(r"(https?://[^/]+/in/[^/]+)", url)
    return m.group(1) if m else url


@dataclass
class ProfileContext:
    profile_url: str = ""
    name: str = ""
    headline: str = ""
    page_text: str = ""
    hiring_area: str = ""
    company_confirmed: bool = False
    recruiter_confirmed: bool = False
    is_first_degree: bool = False
    has_message: bool = False
    has_connect: bool = False
    is_pending: bool = False


@dataclass
class OutreachLogRow:
    name: str
    profile_url: str
    company_confirmed: str
    recruiter_confirmed: str
    message_sent: str
    message_type: str
    reason_skipped: str
    date_contacted: str


def _log_path() -> Path:
    if _active_run is None:
        raise RuntimeError("Outreach run not initialized")
    path = _active_run.recruiter_csv
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def load_outreach_log() -> list[dict[str, str]]:
    path = _log_path()
    if not path.exists():
        return []
    rows: list[dict[str, str]] = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if "company_confirmed" not in row and "company_confirmed" in row:
                row["company_confirmed"] = row.pop("company_confirmed", "")
            rows.append(row)
    return rows


def append_outreach_log(row: OutreachLogRow) -> None:
    path = _log_path()
    write_header = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=OUTREACH_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(
            {
                "name": row.name,
                "profile_url": row.profile_url,
                "company_confirmed": row.company_confirmed,
                "recruiter_confirmed": row.recruiter_confirmed,
                "message_sent": row.message_sent,
                "message_type": row.message_type,
                "reason_skipped": row.reason_skipped,
                "date_contacted": row.date_contacted,
            }
        )


def already_sent(profile_url: str, *, force: bool) -> bool:
    if force:
        return False
    norm = _normalize_profile_url(profile_url)
    for row in load_outreach_log():
        if _normalize_profile_url(row.get("profile_url", "")) != norm:
            continue
        if (row.get("message_sent") or "").strip().lower() == "yes":
            return True
    return False


def crawl_profile_urls(page: Page, pages: int, search_url: str) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []

    for page_num in range(1, pages + 1):
        if not navigate_search_page(page, search_url, page_num):
            break

        for _ in range(3):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
            _sleep(p2.LINKEDIN_SCROLL_PAUSE_MIN, p2.LINKEDIN_SCROLL_PAUSE_MAX)
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            _sleep(p2.LINKEDIN_SCROLL_PAUSE_MIN, p2.LINKEDIN_SCROLL_PAUSE_MAX)

        links = page.eval_on_selector_all(
            "a[href*='/in/']",
            "els => els.map(e => e.href).filter(h => h && h.includes('/in/'))",
        )
        new_on_page = 0
        for href in links:
            norm = _normalize_profile_url(href)
            if not norm or norm in seen:
                continue
            if "/in/" not in norm:
                continue
            seen.add(norm)
            ordered.append(norm)
            new_on_page += 1
        print(f"  Page {page_num}/{pages}: {new_on_page} new URLs (total {len(ordered)})")

    return ordered


def _page_main_text(page: Page) -> str:
    try:
        return page.locator("main").first.inner_text(timeout=8000)
    except Exception:
        try:
            return page.inner_text("body")[:12000]
        except Exception:
            return ""


def scrape_profile(page: Page, profile_url: str, *, company_name: str) -> ProfileContext:
    ctx = ProfileContext(profile_url=_normalize_profile_url(profile_url))
    page.goto(ctx.profile_url, wait_until="domcontentloaded")
    _sleep(p2.LINKEDIN_PAGE_BEFORE_SCROLL_MIN, p2.LINKEDIN_PAGE_BEFORE_SCROLL_MAX)

    try:
        name_el = page.locator("h1").first
        if name_el.count():
            ctx.name = (name_el.inner_text(timeout=5000) or "").strip()
    except Exception:
        pass

    try:
        headline = page.locator("div.text-body-medium").first
        if headline.count():
            ctx.headline = (headline.inner_text(timeout=3000) or "").strip()
    except Exception:
        pass

    ctx.page_text = _page_main_text(page)
    lower = ctx.page_text.lower()
    needle = company_name.lower().strip()
    ctx.company_confirmed = bool(needle) and needle in lower

    headline_lower = ctx.headline.lower()
    recruiter_kw = [k.lower() for k in config.RECRUITER_TITLE_KEYWORDS]
    eng_kw = [k.lower() for k in config.ENGINEERING_HIRING_KEYWORDS]

    ctx.recruiter_confirmed = any(k in headline_lower or k in lower[:4000] for k in recruiter_kw)
    if not ctx.recruiter_confirmed:
        ctx.recruiter_confirmed = any(k in headline_lower for k in eng_kw) and any(
            r in headline_lower for r in ("recruit", "talent", "hiring", "acquisition")
        )

    for kw in eng_kw:
        if kw in headline_lower:
            ctx.hiring_area = ctx.headline
            break

    # Connection affordances on profile top card
    for label in page.locator("main button, main a").all()[:40]:
        try:
            text = (label.inner_text(timeout=500) or "").strip()
            aria = (label.get_attribute("aria-label") or "").lower()
            combined = f"{text} {aria}".lower()
            if "1st" in combined:
                ctx.is_first_degree = True
            if text == "Message" or "message" in aria:
                ctx.has_message = True
            if text == "Connect" or "connect" in aria:
                ctx.has_connect = True
            if "pending" in combined:
                ctx.is_pending = True
        except Exception:
            continue

    return ctx


def open_message_composer(page: Page) -> bool:
    selectors = [
        "button:has-text('Message')",
        "a:has-text('Message')",
        "[aria-label*='Message']",
    ]
    for sel in selectors:
        loc = page.locator(sel).first
        if loc.count() and loc.is_visible():
            try:
                loc.click(timeout=5000)
                return True
            except Exception:
                continue
    return False


def send_connect_with_note(page: Page, note: str) -> bool:
    connect = page.locator("button:has-text('Connect'), main button:has-text('Connect')").first
    if not connect.count() or not connect.is_visible():
        return False
    try:
        connect.click(timeout=5000)
        _sleep(p2.LINKEDIN_MODAL_WAIT_MIN, p2.LINKEDIN_MODAL_WAIT_MAX)
    except Exception:
        return False

    add_note = page.locator("button:has-text('Add a note'), button[aria-label*='Add a note']").first
    if add_note.count() and add_note.is_visible():
        add_note.click(timeout=3000)
        _sleep(0.5, 1.2)

    if not type_connect_note(page, note[:300]):
        return False

    for sel in ["button:has-text('Send')", "button[aria-label*='Send']", "button:has-text('Send now')"]:
        btn = page.locator(sel).first
        if btn.count() and btn.is_visible():
            btn.click(timeout=5000)
            _sleep(1.5, 3.0)
            return True

    # Fallback: send without note modal path
    dismiss = page.locator("button:has-text('Send without a note')").first
    if dismiss.count():
        dismiss.click(timeout=3000)
        return True
    return False


def choose_message_kind(ctx: ProfileContext) -> tuple[str, str]:
    """Returns (internal_type, display_message_type)."""
    if ctx.is_pending:
        return "", "Skipped"
    if ctx.is_first_degree or ctx.has_message:
        return "main", "Main message"
    if ctx.has_connect:
        return "connect", "Connection request"
    return "", "Skipped"


def process_profile(
    page: Page,
    profile_url: str,
    *,
    dry_run: bool,
    force: bool,
    sends_remaining: int,
) -> tuple[int, OutreachLogRow]:
    """Returns updated sends_remaining and log row."""
    today = datetime.now().strftime("%Y-%m-%d")
    norm_url = _normalize_profile_url(profile_url)

    if already_sent(norm_url, force=force):
        row = OutreachLogRow(
            name="",
            profile_url=norm_url,
            company_confirmed="",
            recruiter_confirmed="",
            message_sent="No",
            message_type="Skipped",
            reason_skipped="Already logged as sent",
            date_contacted=today,
        )
        append_outreach_log(row)
        print(f"  Skip (log): {norm_url}")
        return sends_remaining, row

    company = _active_run.company if _active_run else ""
    ctx = scrape_profile(page, norm_url, company_name=company)
    print(f"  Profile: {ctx.name or '?'} | {ctx.headline[:60] if ctx.headline else ''}")

    co_flag = "Yes" if ctx.company_confirmed else "No"
    rec = "Yes" if ctx.recruiter_confirmed else "No"

    if not ctx.company_confirmed:
        row = OutreachLogRow(
            name=ctx.name,
            profile_url=norm_url,
            company_confirmed=co_flag,
            recruiter_confirmed=rec,
            message_sent="No",
            message_type="Skipped",
            reason_skipped=f"Not at {company}",
            date_contacted=today,
        )
        append_outreach_log(row)
        return sends_remaining, row

    if not ctx.recruiter_confirmed:
        row = OutreachLogRow(
            name=ctx.name,
            profile_url=norm_url,
            company_confirmed=co_flag,
            recruiter_confirmed=rec,
            message_sent="No",
            message_type="Skipped",
            reason_skipped="Not recruiting/talent role",
            date_contacted=today,
        )
        append_outreach_log(row)
        return sends_remaining, row

    internal_type, display_type = choose_message_kind(ctx)
    if not internal_type:
        reason = "Pending connection" if ctx.is_pending else "No Message or Connect action"
        row = OutreachLogRow(
            name=ctx.name,
            profile_url=norm_url,
            company_confirmed=co_flag,
            recruiter_confirmed=rec,
            message_sent="No",
            message_type="Skipped",
            reason_skipped=reason,
            date_contacted=today,
        )
        append_outreach_log(row)
        return sends_remaining, row

    thread_text = ""
    has_prior = False
    if internal_type in ("main", "followup_noreply"):
        if open_message_composer(page):
            thread_text = read_message_thread(page)
            has_prior = len(thread_text.strip()) > 80
            if thread_looks_like_duplicate(
                thread_text,
                p2.RESUME_LINK or "",
                company=company,
                role=_active_run.role if _active_run else "",
            ):
                row = OutreachLogRow(
                    name=ctx.name,
                    profile_url=norm_url,
                    company_confirmed=co_flag,
                    recruiter_confirmed=rec,
                    message_sent="No",
                    message_type="Skipped",
                    reason_skipped="Duplicate outreach in thread",
                    date_contacted=today,
                )
                append_outreach_log(row)
                page.keyboard.press("Escape")
                return sends_remaining, row

    first = _first_name(ctx.name)
    message = generate_outreach_message(
        message_type=internal_type,
        first_name=first,
        company=company,
        role=_active_run.role if _active_run else "",
        headline=ctx.headline,
        hiring_area=ctx.hiring_area,
        resume_link=p2.RESUME_LINK or "",
        prior_thread_excerpt=thread_text,
        has_prior_conversation=has_prior,
    )

    print(f"  Message type: {display_type}")
    print("  --- message preview ---")
    print(message[:500] + ("..." if len(message) > 500 else ""))
    print("  -----------------------")

    if dry_run:
        row = OutreachLogRow(
            name=ctx.name,
            profile_url=norm_url,
            company_confirmed=co_flag,
            recruiter_confirmed=rec,
            message_sent="No",
            message_type=display_type,
            reason_skipped="Dry run",
            date_contacted=today,
        )
        append_outreach_log(row)
        return sends_remaining, row

    if sends_remaining <= 0:
        row = OutreachLogRow(
            name=ctx.name,
            profile_url=norm_url,
            company_confirmed=co_flag,
            recruiter_confirmed=rec,
            message_sent="No",
            message_type="Skipped",
            reason_skipped="Session cap reached",
            date_contacted=today,
        )
        append_outreach_log(row)
        return sends_remaining, row

    sent = False
    if internal_type == "main":
        if not open_message_composer(page):
            open_message_composer(page)
        thread_dir = (
            _active_run.log_dir / "thread_checks"
            if _active_run
            else p2.LOGS_LINKEDIN_DIR / "thread_checks"
        )
        skip, skip_reason = should_skip_recent_send(
            page,
            name=ctx.name,
            output_dir=thread_dir,
            company=company,
            role=_active_run.role if _active_run else "",
        )
        if skip:
            row = OutreachLogRow(
                name=ctx.name,
                profile_url=norm_url,
                company_confirmed=co_flag,
                recruiter_confirmed=rec,
                message_sent="No",
                message_type="Skipped",
                reason_skipped=skip_reason or "Recent message in thread (7d)",
                date_contacted=today,
            )
            append_outreach_log(row)
            dismiss_message_overlay(page)
            return sends_remaining, row
        sent = send_message_in_composer(page, message)
    elif internal_type == "connect":
        sent = send_connect_with_note(page, message)

    if sent:
        sends_remaining -= 1
        row = OutreachLogRow(
            name=ctx.name,
            profile_url=norm_url,
            company_confirmed=co_flag,
            recruiter_confirmed=rec,
            message_sent="Yes",
            message_type=display_type,
            reason_skipped="",
            date_contacted=today,
        )
    else:
        row = OutreachLogRow(
            name=ctx.name,
            profile_url=norm_url,
            company_confirmed=co_flag,
            recruiter_confirmed=rec,
            message_sent="No",
            message_type="Skipped",
            reason_skipped="Send failed",
            date_contacted=today,
        )

    append_outreach_log(row)
    _sleep(p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS, p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS)
    return sends_remaining, row


def _parse_date(s: str) -> datetime | None:
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d")
    except ValueError:
        return None


def follow_up_candidates() -> list[dict[str, str]]:
    rows = load_outreach_log()
    cutoff = datetime.now() - timedelta(
        days=getattr(config, "OUTREACH_FOLLOWUP_DAYS", 7)
    )
    sent_main: dict[str, dict[str, str]] = {}
    followup_done: set[str] = set()

    for row in rows:
        url = _normalize_profile_url(row.get("profile_url", ""))
        if not url:
            continue
        mtype = (row.get("message_type") or "").strip()
        if mtype == "Follow-up":
            followup_done.add(url)
        if (row.get("message_sent") or "").lower() == "yes" and mtype == "Main message":
            sent_main[url] = row

    eligible: list[dict[str, str]] = []
    for url, row in sent_main.items():
        if url in followup_done:
            continue
        dt = _parse_date(row.get("date_contacted", ""))
        if dt and dt <= cutoff:
            eligible.append(row)
    return eligible


def run_follow_up_only(page: Page, *, dry_run: bool, max_per_session: int) -> None:
    candidates = follow_up_candidates()
    if not candidates:
        print("No profiles eligible for follow-up.")
        return

    print(f"Follow-up eligible: {len(candidates)}")
    sends_left = max_per_session

    for row in candidates:
        if sends_left <= 0 and not dry_run:
            print("Session cap reached.")
            break
        url = _normalize_profile_url(row.get("profile_url", ""))
        name = row.get("name", "")
        print(f"\nFollow-up: {name} | {url}")
        page.goto(url, wait_until="domcontentloaded")
        _sleep(2.0, 4.0)

        thread_text = ""
        if open_message_composer(page):
            thread_text = read_message_thread(page)
        if thread_has_followup(thread_text):
            print("  Skip: follow-up already present in thread")
            continue

        message = generate_outreach_message(
            message_type="followup_noreply",
            first_name=_first_name(name),
            company=_active_run.company if _active_run else "",
            role=_active_run.role if _active_run else "",
            resume_link=p2.RESUME_LINK or "",
            prior_thread_excerpt=thread_text,
        )
        print(message[:400])
        today = datetime.now().strftime("%Y-%m-%d")

        if dry_run:
            append_outreach_log(
                OutreachLogRow(
                    name=name,
                    profile_url=url,
                    company_confirmed="Yes",
                    recruiter_confirmed="Yes",
                    message_sent="No",
                    message_type="Follow-up",
                    reason_skipped="Dry run",
                    date_contacted=today,
                )
            )
            continue

        if send_message_in_composer(page, message):
            sends_left -= 1
            append_outreach_log(
                OutreachLogRow(
                    name=name,
                    profile_url=url,
                    company_confirmed="Yes",
                    recruiter_confirmed="Yes",
                    message_sent="Yes",
                    message_type="Follow-up",
                    reason_skipped="",
                    date_contacted=today,
                )
            )
            print("  Follow-up sent.")
        else:
            print("  Follow-up send failed.")
        _sleep(p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS, p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS)


def run_outreach(
    *,
    pages: int,
    max_per_session: int,
    dry_run: bool,
    force: bool,
    follow_up_only: bool,
    company: str | None = None,
    role: str | None = None,
    search_url: str | None = None,
) -> None:
    global _active_run
    _active_run = build_run(company=company, role=role, search_url=search_url)
    print(f"Company: {_active_run.company} | Role: {_active_run.role} | Logs: {_active_run.log_dir}")

    with sync_playwright() as pw:
        context = persistent_context(pw)
        page = context.pages[0] if context.pages else context.new_page()

        if not login_linkedin(page):
            context.close()
            return

        if follow_up_only:
            run_follow_up_only(page, dry_run=dry_run, max_per_session=max_per_session)
            context.close()
            return

        profiles = crawl_profile_urls(page, pages, _active_run.search_url)
        print(f"\nProcessing {len(profiles)} profiles (cap {max_per_session} sends)...")
        sends_left = max_per_session

        for i, url in enumerate(profiles, 1):
            print(f"\n[{i}/{len(profiles)}] {url}")
            sends_left, _ = process_profile(
                page,
                url,
                dry_run=dry_run,
                force=force,
                sends_remaining=sends_left,
            )
            if sends_left <= 0 and not dry_run:
                print("\nSession send cap reached; remaining profiles skipped until next run.")

        context.close()

    print(f"\nLog: {_log_path()}")


def main() -> None:
    parser = argparse.ArgumentParser(description="LinkedIn recruiter outreach (any company)")
    parser.add_argument(
        "--url",
        dest="search_url",
        default="",
        help="Optional search URL (default: LINKEDIN_OUTREACH_SEARCH_URL in variables.env)",
    )
    parser.add_argument(
        "--company",
        default="",
        help="Company name for messages and logs (e.g. Google, Stripe, Airbnb)",
    )
    parser.add_argument(
        "--role",
        default="",
        help="Target role for messages (e.g. Software Engineering, ML Engineer); default from config",
    )
    parser.add_argument("--pages", type=int, default=config.LINKEDIN_OUTREACH_PAGES)
    parser.add_argument(
        "--max-per-session",
        type=int,
        default=config.LINKEDIN_OUTREACH_MAX_PER_SESSION,
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate and log without sending")
    parser.add_argument("--force", action="store_true", help="Ignore prior sent log entries")
    parser.add_argument(
        "--follow-up-only",
        action="store_true",
        help="Send no-reply follow-ups for Main messages older than OUTREACH_FOLLOWUP_DAYS",
    )
    args = parser.parse_args()

    run_outreach(
        pages=args.pages,
        max_per_session=args.max_per_session,
        dry_run=args.dry_run,
        force=args.force,
        follow_up_only=args.follow_up_only,
        company=args.company or None,
        role=args.role or None,
        search_url=args.search_url or None,
    )


if __name__ == "__main__":
    main()
