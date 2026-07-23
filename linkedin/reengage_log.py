"""Log for ghosted-connection re-engagement (inbox-only, separate from outreach log)."""

from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path

from config import settings as config
from config import environment as p2

REENGAGE_LOG_FILENAME = "reengage_log.csv"

REENGAGE_LOG_COLUMNS = [
    "name",
    "profile_url",
    "headline",
    "template_bucket",
    "template_id",
    "date_contacted",
    "send_status",
    "message_sent",
    "reason",
    "thread_url",
]


def reengage_log_path() -> Path:
    path = p2.LOGS_LINKEDIN_DIR / REENGAGE_LOG_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def normalize_profile_url(url: str) -> str:
    url = (url or "").split("?")[0].rstrip("/")
    m = re.search(r"(https?://[^/]+/in/[^/]+)", url, re.I)
    return m.group(1) if m else url


def load_reengage_log() -> list[dict[str, str]]:
    path = reengage_log_path()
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


def _cooldown_days() -> int:
    return int(getattr(config, "REENGAGE_COOLDOWN_DAYS", 30))


def should_skip_from_reengage_log(
    *,
    profile_url: str = "",
    name: str = "",
    force_resend: bool = False,
) -> tuple[bool, str]:
    if force_resend:
        return False, ""
    norm = normalize_profile_url(profile_url)
    name_key = (name or "").strip().lower()
    cutoff_days = _cooldown_days()
    now = datetime.now()

    for row in load_reengage_log():
        row_url = normalize_profile_url(row.get("profile_url", ""))
        if norm and row_url and row_url != norm:
            if not (name_key and (row.get("name") or "").strip().lower() == name_key):
                continue
        elif name_key and (row.get("name") or "").strip().lower() == name_key:
            pass
        elif norm and row_url:
            continue
        else:
            continue

        status = (row.get("send_status") or "").strip().lower()
        if status != "sent":
            continue
        dt = _parse_date(row.get("date_contacted", ""))
        if not dt:
            continue
        age = (now - dt).days
        if age < cutoff_days:
            return True, f"Re-engaged {age}d ago (within {cutoff_days}d cooldown)"

    return False, ""


def enrich_conversations_thread_urls(conversations: list[dict]) -> list[dict]:
    """Fill missing thread_url from prior log rows (any status) so opens skip inbox scroll."""
    by_name: dict[str, str] = {}
    by_profile: dict[str, str] = {}
    for row in load_reengage_log():
        url = (row.get("thread_url") or "").strip()
        if not url or "/messaging/thread/" not in url:
            continue
        name_key = (row.get("name") or "").strip().lower()
        prof = normalize_profile_url(row.get("profile_url", ""))
        if name_key:
            by_name[name_key] = url
        if prof:
            by_profile[prof] = url

    filled = 0
    for conv in conversations:
        if (conv.get("thread_url") or "").strip():
            continue
        name_key = (conv.get("name") or "").strip().lower()
        prof = normalize_profile_url(conv.get("profile_url", ""))
        url = by_profile.get(prof) or by_name.get(name_key) or ""
        if url:
            conv["thread_url"] = url
            filled += 1
    if filled:
        print(f"   Restored {filled} thread URLs from reengage_log.csv")
    return conversations


def append_reengage_log(
    *,
    name: str,
    profile_url: str,
    headline: str = "",
    template_bucket: str = "",
    template_id: str = "",
    send_status: str,
    message_sent: str = "No",
    reason: str = "",
    thread_url: str = "",
) -> None:
    path = reengage_log_path()
    write_header = not path.exists() or path.stat().st_size == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=REENGAGE_LOG_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(
            {
                "name": name,
                "profile_url": normalize_profile_url(profile_url),
                "headline": headline,
                "template_bucket": template_bucket,
                "template_id": template_id,
                "date_contacted": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "send_status": send_status,
                "message_sent": message_sent,
                "reason": reason,
                "thread_url": thread_url,
            }
        )
