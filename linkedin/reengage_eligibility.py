"""Eligibility checks for ghosted inbox re-engagement."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import Page

from linkedin.inbox_crawler import parse_relative_days
from linkedin.name_utils import name_is_blocked
from linkedin.openai_helpers import thread_inbound_blocks_send
from linkedin.openai_reengage import analyze_thread_for_reengage
from linkedin.reengage_log import should_skip_from_reengage_log
from linkedin.reengage_templates import (
    classify_recipient_bucket,
    outbound_has_recent_job_ask,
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


def _trust_vision_eligible(result: dict[str, Any], *, min_days: int) -> bool:
    if not result.get("eligible"):
        return False
    confidence = str(result.get("confidence") or "low").lower()
    if confidence == "low":
        return False
    skip_type = str(result.get("skip_type") or "none").lower()
    if skip_type in ("unclear", "active_recent", "they_replied", "ongoing_discussion"):
        return False
    ago = result.get("last_outbound_days_ago")
    if ago is not None:
        try:
            if int(ago) < min_days:
                return False
        except (TypeError, ValueError):
            pass
    return True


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

    if not conv.get("last_from_me"):
        return False, "Last message not from you (inbox preview)"

    days = conv.get("last_activity_days_ago")
    if days is not None and days < _min_days():
        return False, f"Last activity {days}d ago (< {_min_days()}d)"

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
    if thread_has_reengage_message(thread_text):
        return False, "Re-engage message already in thread", {}

    if thread_inbound_blocks_send(thread_text, company=""):
        return False, "Recipient declined or wrong contact (text)", {}

    if outbound_has_recent_job_ask(thread_text):
        return False, "Recent outbound asked for job/referral", {}

    meta: dict[str, Any] = {"thread_text_len": len(thread_text)}

    if p2.OPENAI_API_KEYS:
        shot = capture_thread_screenshot(page, output_dir, name)
        if shot:
            try:
                result = analyze_thread_for_reengage(
                    shot, recipient_name=name, min_days=min_days
                )
                meta["vision"] = result
                if _trust_vision_eligible(result, min_days=min_days):
                    return True, result.get("reason") or "Ghosted thread (vision)", meta
                if result.get("eligible") and str(result.get("confidence")) != "high":
                    pass
                reason = result.get("reason") or result.get("skip_type") or "Not eligible"
                return False, f"Thread check: {reason}", meta
            except Exception as exc:
                print(f"   Thread vision failed ({exc}); text fallback...")

    # Text fallback: last from me + old enough from inbox list
    if conv:
        days = conv.get("last_activity_days_ago")
        if days is None:
            days = parse_relative_days(conv.get("time_label", ""))
        if conv.get("last_from_me") and days is not None and days >= min_days:
            return True, f"Ghosted outbound (~{days}d, text fallback)", meta

    return False, "Could not confirm ghosted thread", meta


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
