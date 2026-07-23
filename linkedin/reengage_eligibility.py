"""Eligibility checks for ghosted inbox re-engagement."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import Page

from linkedin.inbox_crawler import inbox_days_confidently_too_recent, parse_relative_days
from linkedin.name_utils import name_is_blocked
from linkedin.openai_helpers import thread_inbound_blocks_send
from linkedin.openai_reengage import (
    analyze_thread_for_reengage,
    analyze_thread_text_for_reengage,
)
from linkedin.reengage_log import should_skip_from_reengage_log
from linkedin.reengage_templates import (
    classify_recipient_bucket,
    thread_has_reengage_message,
)
from linkedin.thread_history_check import (
    capture_thread_screenshot,
    read_message_thread,
    scroll_thread_to_recent,
    wait_for_thread_loaded,
)
from linkedin.send_message import _profile_messaging_state
from config import settings as config
from config import environment as p2


def _min_days() -> int:
    return int(getattr(config, "REENGAGE_MIN_DAYS", 7))


def _parse_days_ago(result: dict[str, Any]) -> int | None:
    ago = result.get("last_outbound_days_ago")
    if ago is None:
        return None
    try:
        return int(ago)
    except (TypeError, ValueError):
        return None


def _ghosted_followup_eligible(result: dict[str, Any], *, min_days: int) -> tuple[bool, str] | None:
    """
    Follow up when they ghosted you: your last message, no reply after it, old enough.
    Overrides OpenAI false skips like 'no reply since last message' or old job-ask outreach.
    """
    skip_type = str(result.get("skip_type") or "none").lower()
    if skip_type in (
        "they_replied",
        "ongoing_discussion",
        "declined",
        "already_reengaged",
    ):
        return None

    if result.get("has_inbound_after_outbound"):
        return None

    if not result.get("last_message_from_me"):
        return None

    ago = _parse_days_ago(result)
    if ago is not None and ago < min_days:
        return None

    reason_l = str(result.get("reason") or "").lower()
    if skip_type == "active_recent" or (
        ago is not None and ago < min_days
    ):
        return None

    # Old job/referral outreach they ignored → still follow up with curious re-engage
    if any(
        p in reason_l
        for p in ("job ask", "job/referral", "referral", "resume", "application", "hiring")
    ):
        if ago is None:
            return None
        if ago >= min_days:
            return (
                True,
                f"Ghosted {ago}d after prior outreach; curious follow-up",
            )
        return None

    if result.get("eligible"):
        return True, str(result.get("reason") or "Ghosted thread (OpenAI)")

    # Model described ghosting but marked ineligible
    ghost_signals = (
        "no reply",
        "no_reply",
        "never replied",
        "didn't reply",
        "did not reply",
        "has not replied",
        "no response",
        "ghosted",
        "left on read",
        "unanswered",
        "no_reply_after",
    )
    if any(s in reason_l for s in ghost_signals):
        label = f"Ghosted follow-up ({ago}d)" if ago is not None else "Ghosted follow-up"
        return True, label

    if skip_type in ("none", "unclear", "job_ask_recent") and ago is not None and ago >= min_days:
        return True, f"Ghosted {ago}d; follow-up OK"

    return None


def _openai_eligibility_decision(
    result: dict[str, Any],
    *,
    min_days: int,
) -> tuple[bool | None, str]:
    """
    Interpret OpenAI thread analysis.
    Returns (True/False, reason) or (None, reason) when confidence is too low.
    """
    confidence = str(result.get("confidence") or "low").lower()
    skip_type = str(result.get("skip_type") or "none").lower()
    reason = str(result.get("reason") or skip_type or "OpenAI check").strip()

    if confidence == "low":
        return None, f"Low confidence: {reason}"

    ghost_ok = _ghosted_followup_eligible(result, min_days=min_days)
    if ghost_ok is not None:
        return ghost_ok

    if result.get("has_inbound_after_outbound"):
        return False, "They replied after your last message (OpenAI)"

    if skip_type in ("they_replied", "ongoing_discussion", "declined"):
        return False, reason or skip_type

    ago = result.get("last_outbound_days_ago")
    if ago is not None:
        try:
            if int(ago) < min_days:
                return False, f"Last activity {int(ago)}d ago (< {min_days}d, OpenAI)"
        except (TypeError, ValueError):
            pass

    if skip_type in ("active_recent",):
        return False, reason or "Too recent (OpenAI)"

    if skip_type == "job_ask_recent":
        ago_val = result.get("last_outbound_days_ago")
        try:
            ago_int = int(ago_val) if ago_val is not None else None
        except (TypeError, ValueError):
            ago_int = None
        if ago_int is not None and ago_int >= min_days:
            if result.get("last_message_from_me") and not result.get(
                "has_inbound_after_outbound"
            ):
                return (
                    True,
                    f"Ghosted {ago_int}d after older outreach; curious re-engage OK",
                )
        return False, reason or "Job/referral ask too recent (OpenAI)"

    if result.get("eligible"):
        if not result.get("last_message_from_me", True):
            return False, "Last message is not from you (OpenAI)"
        return True, reason or "Ghosted thread (OpenAI)"

    if skip_type in (
        "already_reengaged",
        "job_ask_recent",
        "unclear",
        "none",
    ):
        return False, reason or skip_type

    return False, reason or "Not eligible (OpenAI)"


def prefilter_inbox_row(conv: dict[str, Any], *, force_resend: bool) -> tuple[bool, str]:
    """Fast filters before opening thread."""
    name = (conv.get("name") or "").strip()
    blocked, reason = name_is_blocked(name)
    if blocked:
        return False, reason

    skip_log, log_reason = should_skip_from_reengage_log(
        profile_url=conv.get("profile_url", ""),
        name=name,
        force_resend=force_resend,
    )
    if skip_log:
        return False, log_reason

    days = conv.get("last_activity_days_ago")
    if inbox_days_confidently_too_recent(days, min_days=_min_days()):
        return False, f"Last activity {days}d ago (< {_min_days()}d, inbox sidebar)"

    return True, ""


def check_thread_eligibility(
    page: Page,
    *,
    name: str,
    output_dir: Path,
    conv: dict[str, Any] | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """
    Open thread must already be visible. Returns (eligible, reason, metadata).
    """
    min_days = _min_days()
    wait_for_thread_loaded(page)
    scroll_thread_to_recent(page)

    thread_text = read_message_thread(page)
    meta: dict[str, Any] = {"thread_text_len": len(thread_text)}

    if p2.OPENAI_API_KEYS:
        shot = capture_thread_screenshot(page, output_dir, name)
        if shot:
            try:
                result = analyze_thread_for_reengage(
                    shot, recipient_name=name, min_days=min_days
                )
                meta["vision"] = result
                decision, reason = _openai_eligibility_decision(result, min_days=min_days)
                if decision is True:
                    return True, reason, meta
                if decision is False:
                    return False, reason, meta
                print(f"   Thread vision unclear ({reason}); trying text OpenAI...")
            except Exception as exc:
                print(f"   Thread vision failed ({exc}); trying text OpenAI...")

        if thread_text.strip():
            try:
                text_result = analyze_thread_text_for_reengage(
                    thread_text,
                    recipient_name=name,
                    min_days=min_days,
                )
                meta["text_openai"] = text_result
                decision, reason = _openai_eligibility_decision(
                    text_result, min_days=min_days
                )
                if decision is True:
                    return True, reason, meta
                if decision is False:
                    return False, reason, meta
            except Exception as exc:
                print(f"   Thread text OpenAI failed ({exc}); heuristic fallback...")

    if thread_has_reengage_message(thread_text):
        return False, "Re-engage message already in thread", meta

    if thread_inbound_blocks_send(thread_text, company=""):
        return False, "Recipient declined or wrong contact (text)", meta

    if conv:
        days = conv.get("last_activity_days_ago")
        if days is None:
            days = parse_relative_days(conv.get("time_label", ""))
        if days is not None and days >= min_days:
            return True, f"Ghosted outbound (~{days}d, heuristic)", meta

    return False, "Could not confirm ghosted thread (need OpenAI or clearer dates)", meta


def thread_has_message_composer(page: Page) -> bool:
    """True when the open thread shows a message box (1st-degree / can message)."""
    selectors = (
        "div.msg-form__contenteditable",
        "div[contenteditable='true'][data-artdeco-is-focused]",
        "div.msg-form__msg-content-container div[contenteditable]",
        "[aria-label*='Write a message']",
    )
    for sel in selectors:
        try:
            if page.locator(sel).count() > 0:
                return True
        except Exception:
            continue
    return False


def verify_first_degree_on_profile(page: Page) -> tuple[bool, str]:
    """1st-degree connections can Message from profile."""
    state = _profile_messaging_state(page)
    if state == "message":
        return True, ""
    if state == "pending":
        return False, "Connection pending"
    if state == "connect":
        return False, "Not connected (Connect only)"
    return False, "Message not available (may not be 1st degree)"
