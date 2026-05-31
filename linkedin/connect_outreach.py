#!/usr/bin/env python3
"""Screenshot LinkedIn search → ChatGPT connect notes (≤250 chars) → optional send."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from linkedin.browser_session import login_linkedin, persistent_context, sleep
from linkedin.context import OutreachRun, build_run, navigate_search_page
from linkedin.filters import outreach_recruiters_only, outreach_skip_names, partition_outreach_filters
from linkedin.openai_helpers import generate_outreach_message
from linkedin.openai_vision import analyze_search_screenshot_connect
from linkedin.outreach_log import append_outreach_log, outreach_log_path, preload_seen_keys
from linkedin.screenshot_outreach import (
    capture_one_search_page,
    merge_profile_urls_from_page,
    _search_page_from_shot,
)
from linkedin.send_message import send_from_search_card
from config import settings as config
from config import environment as p2


def _person_key(person: dict) -> str:
    url = (person.get("profile_url") or "").split("?")[0].rstrip("/")
    if "/in/" in url:
        return url
    return (person.get("name") or "").strip().lower()


def _default_connect_note(first_name: str, *, company: str, role: str) -> str:
    return generate_outreach_message(
        message_type="connect",
        first_name=first_name or "there",
        company=company,
        role=role,
        use_openai=bool(p2.OPENAI_API_KEYS),
    )[: int(getattr(config, "LINKEDIN_CONNECT_NOTE_MAX_LEN", 250))]


def _dom_connect_candidates(
    page: Page,
    *,
    company: str,
    role: str,
    page_num: int,
) -> list[dict]:
    from linkedin.screenshot_outreach import extract_people_from_search_dom

    people: list[dict] = []
    for row in extract_people_from_search_dom(
        page, company=company, role=role, max_people=25
    ):
        if row.get("action") == "message":
            continue
        fn = (row.get("name") or "there").split()[0]
        row["action"] = "connect"
        row["message"] = _default_connect_note(fn, company=company, role=role)
        row["search_page"] = page_num
        row["message_sent"] = "No"
        people.append(row)
    return people


def _record_connect(company: str, person: dict, status: str, reason: str) -> None:
    append_outreach_log(
        company=company,
        name=person.get("name", ""),
        profile_url=person.get("profile_url", ""),
        headline=person.get("headline", ""),
        send_status=status,
        message_sent="Yes" if status == "sent" else "No",
        message_type="connect",
        contact_type="connect_request",
        reason=reason,
    )


def connect_people_on_page(
    page: Page,
    people: list[dict],
    *,
    base_search_url: str,
    page_num: int,
    max_connects: int,
    seen: set[str],
    company: str,
    role: str,
    force_resend: bool = False,
) -> int:
    if not people or max_connects <= 0:
        return 0
    if not navigate_search_page(page, base_search_url, page_num):
        return 0
    merge_profile_urls_from_page(page, people)

    sent = 0
    for person in people:
        if sent >= max_connects:
            break
        key = _person_key(person)
        if not key or key in seen:
            if key in seen:
                print(f"  Skip duplicate: {person.get('name')}")
                person["send_status"] = "skipped_duplicate"
            continue

        name = person.get("name", "")
        note = (person.get("message") or "").strip()
        if not name or not note:
            continue

        print(f"\nConnect → {name} (page {page_num})...")
        status, reason, note_used = send_from_search_card(
            page,
            name,
            note,
            "connect",
            profile_url=person.get("profile_url", ""),
            output_dir=None,
            company=company,
            role=role,
            bypass_thread_check=True,
            use_profile_vision=False,
            force_resend=force_resend,
        )
        person["send_status"] = status
        person["action"] = "connect"
        if note_used:
            person["message"] = note_used
        if reason:
            person["skip_reason"] = reason
        _record_connect(company, person, status, reason)

        navigate_search_page(page, base_search_url, page_num)
        sleep(2.0, 4.0)
        if status == "sent":
            person["message_sent"] = "Yes"
            seen.add(key)
            sent += 1
            sleep(
                p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS,
                p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS,
            )
        else:
            person["message_sent"] = "No"
    return sent


def _write_outputs(people: list[dict], output_dir: Path, *, company: str, position: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {company} — connection request notes",
        f"Position searched: {position}",
        "",
    ]
    for i, p in enumerate(people, 1):
        lines.append(f"## {i}. {p.get('name', '?')}")
        if p.get("headline"):
            lines.append(f"**Title:** {p['headline']}")
        lines.append(f"**Status:** {p.get('send_status', 'draft')}")
        lines.append("")
        lines.append(p.get("message", ""))
        lines.append("")
    (output_dir / "connect_notes.md").write_text("\n".join(lines), encoding="utf-8")
    (output_dir / "connect_notes.json").write_text(
        json.dumps(people, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Wrote {output_dir / 'connect_notes.md'}")


def run(
    *,
    company: str,
    position: str,
    role: str,
    pages: int,
    start_page: int,
    batch_size: int,
    do_send: bool,
    max_connects: int,
    use_vision: bool,
    otp: str | None,
    search_url: str | None,
    force_resend: bool,
) -> None:
    if use_vision and not p2.OPENAI_API_KEYS:
        print("ERROR: --use-vision requires OPENAI_API_KEY in variables.env.")
        return

    outreach: OutreachRun = build_run(
        company=company,
        role=role,
        search_url=search_url,
        position=position,
    )
    output_dir = outreach.connect_requests_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    start_page = max(1, start_page)
    print(f"Company: {outreach.company} | Position: {position} | Role: {outreach.role}")
    url_preview = outreach.search_url
    if len(url_preview) > 96:
        url_preview = url_preview[:96] + "..."
    print(f"Search URL: {url_preview}")
    skip_names = outreach_skip_names()
    if skip_names:
        print(f"Skip names: {', '.join(skip_names)}")
    if outreach_recruiters_only():
        print("Recruiters only: yes")
    print(f"Search pages: {start_page}–{pages}")
    print(f"Logs: {output_dir}")
    print(f"Outreach log: {outreach_log_path(outreach.company)}")

    all_people: list[dict] = []
    seen_keys: set[str] = preload_seen_keys(outreach.company) if do_send else set()
    total_sent = 0

    with sync_playwright() as pw:
        context = persistent_context(pw)
        page = context.pages[0] if context.pages else context.new_page()

        if not login_linkedin(page, debug_shots=False, otp=otp):
            context.close()
            return

        batch_off = 0
        for page_num in range(start_page, pages + 1):
            if do_send and total_sent >= max_connects:
                print(f"\nReached --max-connects={max_connects}; stopping.")
                break
            if not navigate_search_page(page, outreach.search_url, page_num):
                break

            print(f"\nPage {page_num}/{pages}")
            page_shots, batch_off = capture_one_search_page(
                page,
                page_num=page_num,
                batch_size=batch_size,
                output_dir=output_dir,
                batch_offset=batch_off,
            )

            page_people: list[dict] = []
            if use_vision:
                for idx, shot_path in enumerate(page_shots, 1):
                    print(f"\nConnect vision: {shot_path.name}...")
                    try:
                        batch_people = analyze_search_screenshot_connect(
                            shot_path,
                            batch_index=idx,
                            company=outreach.company,
                            position=position,
                            role=outreach.role,
                        )
                        for p in batch_people:
                            p["screenshot"] = shot_path.name
                            p["search_page"] = page_num
                            p["action"] = "connect"
                            p["message_sent"] = "No"
                        print(
                            f"  {len(batch_people)} connect targets — "
                            f"{[x['name'] for x in batch_people[:6]]}"
                        )
                        page_people.extend(batch_people)
                    except Exception as exc:
                        print(f"  Vision failed: {exc}")
                        extra = _dom_connect_candidates(
                            page,
                            company=outreach.company,
                            role=outreach.role,
                            page_num=page_num,
                        )
                        seen_names = {(p.get("name") or "").lower() for p in page_people}
                        for p in extra:
                            if (p.get("name") or "").lower() not in seen_names:
                                p["message_source"] = "dom_fallback"
                                page_people.append(p)
                                seen_names.add((p.get("name") or "").lower())
                        if extra:
                            print(f"  DOM fallback added {len(extra)} connect candidate(s)")
                if not page_people:
                    print("  No vision targets; trying DOM connect extraction...")
                    page_people = _dom_connect_candidates(
                        page, company=outreach.company, role=outreach.role, page_num=page_num
                    )
            else:
                page_people = _dom_connect_candidates(
                    page, company=outreach.company, role=outreach.role, page_num=page_num
                )
                print(f"  DOM connect candidates: {len(page_people)}")

            merge_profile_urls_from_page(page, page_people)
            page_people, filtered_people = partition_outreach_filters(page_people)
            if filtered_people:
                print(f"  Filtered out {len(filtered_people)} (blocked names / non-recruiter)")
            all_people.extend(page_people)
            all_people.extend(filtered_people)

            if do_send and page_people:
                remaining = max_connects - total_sent
                print(f"\n--- Send connects on page {page_num} (up to {remaining}) ---")
                n = connect_people_on_page(
                    page,
                    page_people,
                    base_search_url=outreach.search_url,
                    page_num=page_num,
                    max_connects=remaining,
                    seen=seen_keys,
                    company=outreach.company,
                    role=outreach.role,
                    force_resend=force_resend,
                )
                total_sent += n
                print(f"  Sent {n} connects on this page ({total_sent} total)")

        context.close()

    if all_people:
        _write_outputs(all_people, output_dir, company=outreach.company, position=position)
        if do_send:
            sent = sum(1 for p in all_people if p.get("send_status") == "sent")
            print(f"\nDone. Connects sent: {sent}/{len(all_people)}")
        else:
            print("\nNotes generated. Re-run with --send to send connection requests.")
    else:
        print("No connect targets found.")


def main() -> None:
    batch_default = getattr(config, "OUTREACH_SCREENSHOT_BATCH_SIZE", 5)
    parser = argparse.ArgumentParser(
        description="LinkedIn connection requests with ChatGPT notes from search screenshots",
    )
    parser.add_argument("--company", required=True, help="Target company (e.g. Microsoft)")
    parser.add_argument(
        "--position",
        "--title",
        dest="position",
        required=True,
        help="Job title to search (e.g. 'Talent Recruiter') — combined with company for People search",
    )
    parser.add_argument(
        "--role",
        default="",
        help="Your target engineering role for the note (default: LINKEDIN_OUTREACH_ROLE)",
    )
    parser.add_argument("--pages", type=int, default=config.LINKEDIN_OUTREACH_PAGES)
    parser.add_argument(
        "--start-page",
        type=int,
        default=getattr(p2, "LINKEDIN_OUTREACH_START_PAGE", 1),
    )
    parser.add_argument("--batch-size", type=int, default=batch_default)
    parser.add_argument(
        "--url",
        dest="search_url",
        default="",
        help="Optional full People search URL (overrides position+company keywords)",
    )
    parser.add_argument(
        "--use-vision",
        action="store_true",
        help="ChatGPT reads search screenshots and drafts connect notes (recommended)",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="Click Connect and send the note in the browser",
    )
    parser.add_argument(
        "--max-connects",
        type=int,
        default=getattr(config, "LINKEDIN_CONNECT_MAX_PER_SESSION", 20),
    )
    parser.add_argument("--otp", type=str, default="")
    parser.add_argument(
        "--force-resend",
        action="store_true",
        help="Ignore linkedin_outreach_log.csv for prior sends",
    )
    args = parser.parse_args()

    role = args.role or getattr(config, "LINKEDIN_OUTREACH_ROLE", "Software Engineering")
    run(
        company=args.company,
        position=args.position,
        role=role,
        pages=args.pages,
        start_page=args.start_page,
        batch_size=args.batch_size,
        do_send=args.send,
        max_connects=args.max_connects,
        use_vision=args.use_vision,
        otp=args.otp or None,
        search_url=args.search_url or None,
        force_resend=args.force_resend,
    )


if __name__ == "__main__":
    main()
