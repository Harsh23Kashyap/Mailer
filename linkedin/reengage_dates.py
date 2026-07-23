"""Calendar-day cutoff for ghosted re-engage eligibility."""

from __future__ import annotations

from datetime import date, timedelta


def ghosted_cutoff_date(min_days: int) -> date:
    """Last activity must be on or before this date (inclusive)."""
    return date.today() - timedelta(days=min_days)


def ghosted_cutoff_iso(min_days: int) -> str:
    return ghosted_cutoff_date(min_days).isoformat()


def ghosted_eligibility_context(min_days: int) -> str:
    """Prompt block: calendar ghost rule with concrete date example."""
    today = date.today().isoformat()
    cutoff = ghosted_cutoff_iso(min_days)
    example_cutoff = (date(2026, 5, 31) - timedelta(days=min_days)).isoformat()
    return (
        f"Today (run date) is {today}. "
        f"The user's last message in the thread must be dated {cutoff} or earlier "
        f"({min_days} full calendar days ago or more). "
        f"Example: if today were 2026-05-31, last activity must be on or before {example_cutoff}. "
        "Ghosted means: the logged-in user sent the last message; the recipient has not "
        "replied after that message (no inbound after your outbound); the thread is not an "
        "active back-and-forth. Ignore read/seen indicators; only message content and dates count. "
        "last_outbound_days_ago = whole calendar days from that last user message date to today."
    )
