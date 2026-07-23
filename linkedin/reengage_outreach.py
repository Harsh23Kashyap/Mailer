#!/usr/bin/env python3
"""Ghosted 1st-degree inbox re-engagement: curious questions, no job/referral tone."""

from __future__ import annotations

import argparse
import re
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from linkedin.browser_session import login_linkedin, persistent_context, sleep
from linkedin.inbox_crawler import (
    crawl_inbox,
    navigate_inbox,
    open_conversation,
    resolve_profile_url_from_thread,
    return_to_thread_or_inbox,
    save_thread_url_from_page,
)
from linkedin.message_composer import prepare_composer_for_send, send_message_in_composer
from linkedin.openai_reengage import analyze_profile_for_reengage, draft_reengage_message
from linkedin.profile_vision import capture_profile_screenshot
from linkedin.reengage_eligibility import (
    check_thread_eligibility,
    prefilter_inbox_row,
    thread_has_message_composer,
    verify_first_degree_on_profile,
)
from linkedin.reengage_dates import ghosted_cutoff_iso
from linkedin.reengage_log import (
    append_reengage_log,
    enrich_conversations_thread_urls,
    reengage_log_path,
)
from linkedin.reengage_templates import (
    TemplateRotator,
    classify_recipient_bucket,
    message_passes_tone_guard,
)
from linkedin.send_message import _goto_profile
from config import settings as config
from config import environment as p2


def _first_name(full_name: str) -> str:
    parts = (full_name or "").strip().split()
    return parts[0] if parts else "there"


def _output_dir() -> Path:
    d = p2.LOGS_LINKEDIN_DIR / "reengage"
    d.mkdir(parents=True, exist_ok=True)
    (d / "reengage_failures").mkdir(parents=True, exist_ok=True)
    return d


def _save_failure_screenshot(page: Page, output_dir: Path, name: str) -> None:
    out = output_dir / "reengage_failures"
    out.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^\w]+", "_", (name or "unknown").strip()).strip("_")[:40] or "unknown"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = out / f"fail_{slug}_{stamp}.png"
    try:
        page.screenshot(path=str(path), full_page=False)
        print(f"   Saved failure screenshot: {path.name}")
    except Exception as exc:
        print(f"   Could not save failure screenshot: {exc}")


def _append_preview_line(
    previews_path: Path,
    *,
    name: str,
    status: str,
    reason: str,
    message: str,
    bucket: str,
) -> None:
    previews_path.parent.mkdir(parents=True, exist_ok=True)
    header = not previews_path.exists() or previews_path.stat().st_size == 0
    with open(previews_path, "a", encoding="utf-8") as f:
        if header:
            f.write(f"# Re-engage previews — {datetime.now().isoformat()}\n\n")
        f.write(f"## {name} ({status})\n\n")
        f.write(f"- Bucket: {bucket}\n")
        f.write(f"- Reason: {reason or '—'}\n\n")
        if message:
            f.write("```\n")
            f.write(message.strip())
            f.write("\n```\n\n")
        f.write("---\n\n")


def _delay_between_sends() -> None:
    lo = float(getattr(config, "REENGAGE_DELAY_MIN_SECONDS", 20))
    hi = float(getattr(config, "REENGAGE_DELAY_MAX_SECONDS", 60))
    sleep(lo, hi)


def _resolve_headline_and_message(
    page: Page,
    *,
    conv: dict,
    output_dir: Path,
    rotator: TemplateRotator,
    use_profile_vision: bool,
) -> tuple[str, str, str, str]:
    """Returns headline, message, bucket, template_id."""
    from linkedin.reengage_templates import format_template

    name = conv.get("name", "")
    preview = conv.get("preview", "")
    profile_url = (conv.get("profile_url") or "").strip()
    if not profile_url:
        profile_url = resolve_profile_url_from_thread(page)
        if profile_url:
            conv["profile_url"] = profile_url
            print(f"   Resolved profile URL from thread for {name}")

    first = _first_name(name)
    headline = preview[:120]
    prof: dict = {}
    shot = None
    require_vision = bool(getattr(config, "REENGAGE_USE_PROFILE_VISION", True))

    save_thread_url_from_page(page, conv)

    can_message = thread_has_message_composer(page)
    if not can_message and profile_url:
        if _goto_profile(page, profile_url):
            ok_conn, conn_reason = verify_first_degree_on_profile(page)
            if not ok_conn:
                print(f"   Skip {name}: {conn_reason}")
                return_to_thread_or_inbox(page, conv)
                return headline, "", "", ""
            return_to_thread_or_inbox(page, conv)
    elif not can_message:
        print(f"   Skip {name}: No message composer (not connected?)")
        return headline, "", "", ""

    if use_profile_vision and p2.OPENAI_API_KEYS and profile_url:
        if _goto_profile(page, profile_url):
            shot = capture_profile_screenshot(page, output_dir, name)
            if shot:
                prof = analyze_profile_for_reengage(
                    shot, recipient_name=name, headline_hint=preview
                )
                if prof.get("send", True):
                    headline = prof.get("headline") or headline
                    if prof.get("who_summary"):
                        print(f"   Profile: {prof.get('who_summary')[:80]}")
                else:
                    print(
                        f"   Profile hint non-target; drafting from thread anyway: "
                        f"{prof.get('skip_reason') or 'non-target'}"
                    )
            elif require_vision:
                print(f"   Profile vision failed; using inbox preview for draft")
        return_to_thread_or_inbox(page, conv)
    elif require_vision and not profile_url:
        print(f"   No profile URL; drafting from thread preview only")

    bucket = classify_recipient_bucket(headline, preview=preview)
    if bucket == "skip_non_target":
        return headline, "", bucket, ""

    picked = rotator.pick(bucket)
    if not picked:
        return headline, "", bucket, ""

    message = draft_reengage_message(
        first_name=first,
        template=picked,
        headline=headline,
        personalization_hint=prof.get("personalization_hook", ""),
        profile_image_path=shot,
        profile_context=prof,
    )
    ok, guard_reason = message_passes_tone_guard(message)
    if not ok:
        print(f"   Tone guard failed ({guard_reason}); using template.")
        message = format_template(picked, first_name=first)
    return headline, message, bucket, picked.template_id


def _process_one(
    page: Page,
    conv: dict,
    *,
    output_dir: Path,
    previews_path: Path,
    do_send: bool,
    force_resend: bool,
    use_profile_vision: bool,
    rotator: TemplateRotator,
) -> tuple[str, int]:
    """Returns ('sent'|'skipped'|'failed'|'dry_run', 1 if counted as send attempt)."""
    name = (conv.get("name") or "").strip()
    profile_url = conv.get("profile_url", "")
    thread_url = conv.get("thread_url", "")

    try:
        return _process_one_inner(
            page,
            conv,
            output_dir=output_dir,
            previews_path=previews_path,
            do_send=do_send,
            force_resend=force_resend,
            use_profile_vision=use_profile_vision,
            rotator=rotator,
        )
    finally:
        return_to_thread_or_inbox(page, conv)


def _process_one_inner(
    page: Page,
    conv: dict,
    *,
    output_dir: Path,
    previews_path: Path,
    do_send: bool,
    force_resend: bool,
    use_profile_vision: bool,
    rotator: TemplateRotator,
) -> tuple[str, int]:
    name = (conv.get("name") or "").strip()
    profile_url = conv.get("profile_url", "")
    thread_url = conv.get("thread_url", "")

    ok_pre, pre_reason = prefilter_inbox_row(conv, force_resend=force_resend)
    if not ok_pre:
        print(f"   Skip {name}: {pre_reason}")
        append_reengage_log(
            name=name,
            profile_url=profile_url,
            send_status="skipped",
            reason=pre_reason,
            thread_url=thread_url,
        )
        _append_preview_line(
            previews_path, name=name, status="skipped", reason=pre_reason, message="", bucket=""
        )
        return "skipped", 0

    if not open_conversation(page, conv):
        reason = "Could not open thread"
        print(f"   Skip {name}: {reason}")
        append_reengage_log(
            name=name,
            profile_url=profile_url,
            send_status="failed",
            reason=reason,
            thread_url=thread_url,
        )
        _save_failure_screenshot(page, output_dir, name)
        return "failed", 0

    thread_url = conv.get("thread_url", thread_url)

    eligible, elig_reason, _meta = check_thread_eligibility(
        page, name=name, output_dir=output_dir, conv=conv
    )
    if not eligible:
        print(f"   Skip {name}: {elig_reason}")
        append_reengage_log(
            name=name,
            profile_url=profile_url,
            send_status="skipped",
            reason=elig_reason,
            thread_url=thread_url,
        )
        _append_preview_line(
            previews_path,
            name=name,
            status="skipped",
            reason=elig_reason,
            message="",
            bucket="",
        )
        return "skipped", 0

    headline, message, bucket, template_id = _resolve_headline_and_message(
        page,
        conv=conv,
        output_dir=output_dir,
        rotator=rotator,
        use_profile_vision=use_profile_vision,
    )

    if not message:
        reason = "No message (profile skip or non-target)"
        print(f"   Skip {name}: {reason}")
        append_reengage_log(
            name=name,
            profile_url=profile_url,
            headline=headline,
            template_bucket=bucket,
            send_status="skipped",
            reason=reason,
            thread_url=thread_url,
        )
        return "skipped", 0

    _append_preview_line(
        previews_path,
        name=name,
        status="would_send" if not do_send else "sending",
        reason=elig_reason,
        message=message,
        bucket=bucket,
    )

    if not do_send:
        print(f"   [dry-run] Would send to {name} ({bucket}/{template_id})")
        return "dry_run", 0

    if not open_conversation(page, conv):
        reason = "Could not reopen thread for send"
        append_reengage_log(
            name=name,
            profile_url=profile_url,
            headline=headline,
            template_bucket=bucket,
            template_id=template_id,
            send_status="failed",
            reason=reason,
            thread_url=thread_url,
        )
        _save_failure_screenshot(page, output_dir, name)
        return "failed", 0

    prepare_composer_for_send(page)
    if send_message_in_composer(page, message):
        print(f"   Re-engage sent to {name}")
        append_reengage_log(
            name=name,
            profile_url=profile_url,
            headline=headline,
            template_bucket=bucket,
            template_id=template_id,
            send_status="sent",
            message_sent="Yes",
            reason=elig_reason,
            thread_url=thread_url,
        )
        return "sent", 1

    if send_message_in_composer(page, message, retry=True):
        print(f"   Re-engage sent to {name} (retry)")
        append_reengage_log(
            name=name,
            profile_url=profile_url,
            headline=headline,
            template_bucket=bucket,
            template_id=template_id,
            send_status="sent",
            message_sent="Yes",
            reason=elig_reason,
            thread_url=thread_url,
        )
        return "sent", 1

    reason = "Composer send failed"
    print(f"   Failed {name}: {reason}")
    append_reengage_log(
        name=name,
        profile_url=profile_url,
        headline=headline,
        template_bucket=bucket,
        template_id=template_id,
        send_status="failed",
        reason=reason,
        thread_url=thread_url,
    )
    _save_failure_screenshot(page, output_dir, name)
    return "failed", 0


def run(
    *,
    do_send: bool,
    dry_run: bool,
    max_sends: int,
    min_days: int | None,
    cooldown_days: int | None,
    inbox_limit: int | None,
    force_resend: bool,
    otp: str | None,
    use_profile_vision: bool | None,
    start_from: int = 1,
) -> None:
    if do_send and dry_run:
        print("ERROR: Use either --send or --dry-run, not both.")
        return

    if min_days is not None:
        config.REENGAGE_MIN_DAYS = min_days
    if cooldown_days is not None:
        config.REENGAGE_COOLDOWN_DAYS = cooldown_days

    if use_profile_vision is None:
        use_profile_vision = bool(getattr(config, "REENGAGE_USE_PROFILE_VISION", True))

    output_dir = _output_dir()
    previews_path = p2.LOGS_LINKEDIN_DIR / "reengage_previews.md"
    if dry_run or not do_send:
        previews_path.write_text("", encoding="utf-8")

    max_per = max_sends or int(getattr(config, "REENGAGE_MAX_PER_SESSION", 100))
    inbox_max = inbox_limit or int(getattr(config, "REENGAGE_INBOX_MAX_CONVERSATIONS", 500))

    print("LinkedIn ghosted re-engagement (inbox-only)")
    print(f"Mode: {'send' if do_send else 'dry-run'}")
    min_ghost = int(getattr(config, "REENGAGE_MIN_DAYS", 7))
    cutoff = ghosted_cutoff_iso(min_ghost)
    print(f"Max sends: {max_per} | Min ghosted days: {min_ghost}")
    print(
        f"Ghosted rule: your last message on or before {cutoff}; "
        "recipient never replied after it (OpenAI reads thread dates)"
    )
    print(f"Cooldown: {getattr(config, 'REENGAGE_COOLDOWN_DAYS', 30)}d")
    print(f"Log: {reengage_log_path()}")
    print(f"Output: {output_dir}")

    start_row = max(1, int(start_from or 1))

    sent = 0
    skipped = 0
    failed = 0
    dry = 0
    rotator = TemplateRotator()

    with sync_playwright() as pw:
        context = persistent_context(pw)
        page = context.pages[0] if context.pages else context.new_page()

        if not login_linkedin(page, debug_shots=False, otp=otp):
            context.close()
            return

        conversations = crawl_inbox(
            page,
            max_conversations=inbox_max,
            min_days=int(getattr(config, "REENGAGE_MIN_DAYS", 7)),
        )
        conversations = enrich_conversations_thread_urls(conversations)
        if not conversations:
            print("No inbox conversations found.")
            context.close()
            return

        total = len(conversations)
        if start_row > total:
            print(
                f"ERROR: --start-from {start_row} but inbox scan has only {total} rows. "
                f"Raise --inbox-limit to at least {start_row} and rerun."
            )
            context.close()
            return

        if start_row > 1:
            skip_n = start_row - 1
            print(
                f"Start row: {start_row} of {total} "
                f"(skipping first {skip_n} — no thread opens / OpenAI for those)"
            )
        to_process = conversations[start_row - 1 :]

        for i, conv in enumerate(to_process, start_row):
            if do_send and sent >= max_per:
                print(f"\nReached --max-sends={max_per}; stopping.")
                break

            name = conv.get("name", "?")
            print(f"\n[{i}/{total}] {name}")

            status, inc = _process_one(
                page,
                conv,
                output_dir=output_dir,
                previews_path=previews_path,
                do_send=do_send,
                force_resend=force_resend,
                use_profile_vision=use_profile_vision,
                rotator=rotator,
            )

            if status == "sent":
                sent += inc
                if do_send and sent < max_per:
                    _delay_between_sends()
            elif status == "dry_run":
                dry += 1
            elif status == "failed":
                failed += 1
            else:
                skipped += 1

            if do_send and sent >= max_per:
                break

        if not do_send:
            navigate_inbox(page)

        context.close()

    print("\n--- Summary ---")
    if do_send:
        print(f"Sent: {sent} | Skipped: {skipped} | Failed: {failed}")
    else:
        print(f"Dry-run eligible previews: {dry} | Skipped: {skipped} | Failed: {failed}")
        print(f"Previews: {previews_path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Re-engage ghosted 1st-degree LinkedIn threads (curious questions, inbox-only)",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="Send messages (requires login)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List eligible threads and preview messages without sending",
    )
    parser.add_argument(
        "--max-sends",
        type=int,
        default=int(getattr(config, "REENGAGE_MAX_PER_SESSION", 100)),
        help="Max messages per session (default 100)",
    )
    parser.add_argument(
        "--min-days",
        type=int,
        default=None,
        help="Min days since last activity (OpenAI reads thread dates; deep inbox scroll)",
    )
    parser.add_argument(
        "--cooldown-days",
        type=int,
        default=None,
        help="Skip if re-engaged within N days (default 30)",
    )
    parser.add_argument(
        "--inbox-limit",
        type=int,
        default=None,
        help="Max inbox conversations to scan",
    )
    parser.add_argument(
        "--start-from",
        type=int,
        default=1,
        metavar="N",
        help="1-based inbox row to start at (skip earlier rows to save OpenAI calls; e.g. 100)",
    )
    parser.add_argument(
        "--force-resend",
        action="store_true",
        help="Bypass 30-day reengage_log cooldown",
    )
    parser.add_argument("--otp", default=None, help="LinkedIn OTP if prompted")
    args = parser.parse_args()

    if not args.send and not args.dry_run:
        parser.error("Specify --send or --dry-run")

    run(
        do_send=args.send,
        dry_run=args.dry_run,
        max_sends=args.max_sends,
        min_days=args.min_days,
        cooldown_days=args.cooldown_days,
        inbox_limit=args.inbox_limit,
        force_resend=args.force_resend,
        otp=args.otp,
        use_profile_vision=None,
        start_from=args.start_from,
    )


if __name__ == "__main__":
    main()
