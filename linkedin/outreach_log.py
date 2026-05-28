"""Persistent log of LinkedIn outreach attempts per company."""

from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path

from config import settings as config
from config import environment as p2

OUTREACH_LOG_FILENAME = "linkedin_outreach_log.csv"

OUTREACH_LOG_COLUMNS = [
    "name",
    "profile_url",
    "headline",
    "date_contacted",
    "send_status",
    "message_sent",
    "message_type",
    "contact_type",
    "reason",
    "company",
]

_SENT_STATUSES = frozenset({"sent"})
_SKIP_RESEND_STATUSES = frozenset(
    {
        "sent",
        "skipped_recent",
        "skipped_profile",
        "skipped_logged",
    }
)


def outreach_log_path(company: str) -> Path:
    slug = _company_slug(company)
    path = p2.company_log_dir(slug) / OUTREACH_LOG_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _company_slug(company: str) -> str:
    s = re.sub(r"[^\w\s-]", "", (company or "Company").strip())
    s = re.sub(r"[-\s]+", "_", s)
    return (s[:64] or "Company")


def normalize_profile_url(url: str) -> str:
    url = (url or "").split("?")[0].rstrip("/")
    m = re.search(r"(https?://[^/]+/in/[^/]+)", url, re.I)
    return m.group(1) if m else url


def load_outreach_log(company: str) -> list[dict[str, str]]:
    path = outreach_log_path(company)
    if not path.exists():
        return []
    rows: list[dict[str, str]] = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return []
        for row in reader:
            rows.append({k: (v or "") for k, v in row.items()})
    return rows


def _parse_date(s: str) -> datetime | None:
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s[:19], fmt)
        except ValueError:
            continue
    return None


def _recontact_days() -> int:
    return int(getattr(config, "OUTREACH_LOG_RECONTACT_DAYS", 0) or 0) or int(
        getattr(config, "OUTREACH_FOLLOWUP_DAYS", 7)
    )


def find_prior_contact(
    company: str,
    *,
    profile_url: str = "",
    name: str = "",
) -> dict[str, str] | None:
    """Most recent log row for this profile URL (or name if URL empty)."""
    norm = normalize_profile_url(profile_url)
    name_key = (name or "").strip().lower()
    best: dict[str, str] | None = None
    best_dt: datetime | None = None
    for row in load_outreach_log(company):
        row_url = normalize_profile_url(row.get("profile_url", ""))
        if norm and row_url and row_url == norm:
            pass
        elif name_key and (row.get("name") or "").strip().lower() == name_key:
            pass
        else:
            continue
        dt = _parse_date(row.get("date_contacted", ""))
        if best is None or (dt and best_dt and dt > best_dt) or (dt and not best_dt):
            best = row
            best_dt = dt
    return best


def should_skip_from_log(
    company: str,
    *,
    profile_url: str = "",
    name: str = "",
    force_resend: bool = False,
) -> tuple[bool, str]:
    """
    Skip if we already messaged this person recently (or ever for sent=yes).
    force_resend=True ignores the log.
    """
    if force_resend:
        return False, ""

    prior = find_prior_contact(company, profile_url=profile_url, name=name)
    if not prior:
        return False, ""

    status = (prior.get("send_status") or "").strip().lower()
    msg_sent = (prior.get("message_sent") or "").strip().lower() == "yes"
    reason_prev = (prior.get("reason") or "").strip()
    date_s = prior.get("date_contacted", "")
    days = _recontact_days()
    dt = _parse_date(date_s)
    age_days: int | None = None
    if dt:
        age_days = (datetime.now() - dt).days

    if status in _SENT_STATUSES or msg_sent:
        if age_days is not None and age_days < days:
            return (
                True,
                f"Already sent {age_days}d ago ({date_s}); wait {days}d before re-contact",
            )
        if age_days is None:
            return True, f"Already logged as sent ({date_s})"

    if status == "skipped_recent" and age_days is not None and age_days < days:
        return True, f"Skipped recent thread {age_days}d ago ({date_s})"

    if status == "skipped_profile" and "open to work" in reason_prev.lower():
        return True, f"Previously skipped: {reason_prev}"

    if status == "skipped_logged":
        return True, reason_prev or "Previously skipped (log)"

    return False, ""


def append_outreach_log(
    *,
    company: str,
    name: str,
    profile_url: str = "",
    headline: str = "",
    send_status: str,
    message_sent: str = "",
    message_type: str = "",
    contact_type: str = "",
    reason: str = "",
) -> Path:
    path = outreach_log_path(company)
    write_header = not path.exists()
    today = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    row = {
        "name": name,
        "profile_url": normalize_profile_url(profile_url),
        "headline": (headline or "")[:200],
        "date_contacted": today,
        "send_status": send_status,
        "message_sent": message_sent,
        "message_type": message_type,
        "contact_type": contact_type,
        "reason": (reason or "")[:500],
        "company": company,
    }
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=OUTREACH_LOG_COLUMNS, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    return path


def preload_seen_keys(company: str) -> set[str]:
    """Profile URLs / names already messaged (message_sent=Yes) for in-run dedupe."""
    out: set[str] = set()
    for row in load_outreach_log(company):
        if (row.get("message_sent") or "").lower() != "yes":
            continue
        url = normalize_profile_url(row.get("profile_url", ""))
        if url:
            out.add(url)
        name = (row.get("name") or "").strip().lower()
        if name:
            out.add(name)
    return out
