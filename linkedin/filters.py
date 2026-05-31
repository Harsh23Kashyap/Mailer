"""Outreach placeholders: company and role."""

from __future__ import annotations

from dataclasses import dataclass

from config import settings as config
from config import environment as p2
from linkedin.name_utils import name_is_blocked


def default_role() -> str:
    return (getattr(config, "LINKEDIN_OUTREACH_ROLE", None) or "Software Engineering").strip()


def outreach_skip_names() -> list[str]:
    env_names = getattr(p2, "LINKEDIN_OUTREACH_SKIP_NAMES", None)
    if env_names is not None:
        return [str(n).strip().lower() for n in env_names if str(n).strip()]
    raw = getattr(config, "LINKEDIN_OUTREACH_SKIP_NAMES", None) or []
    return [str(n).strip().lower() for n in raw if str(n).strip()]


def outreach_recruiters_only() -> bool:
    flag = getattr(p2, "LINKEDIN_OUTREACH_RECRUITERS_ONLY", None)
    if flag is not None:
        return bool(flag)
    return bool(getattr(config, "LINKEDIN_OUTREACH_RECRUITERS_ONLY", False))


def headline_signals_recruiting(headline: str) -> bool:
    blob = (headline or "").strip().lower()
    if not blob:
        return True
    keywords = getattr(config, "RECRUITER_TITLE_KEYWORDS", [])
    return any(k in blob for k in keywords)


def partition_outreach_filters(
    people: list[dict],
    *,
    recruiters_only: bool | None = None,
) -> tuple[list[dict], list[dict]]:
    """Split into (eligible, skipped) using name blocklist and optional recruiter-only headlines."""
    if recruiters_only is None:
        recruiters_only = outreach_recruiters_only()

    kept: list[dict] = []
    skipped: list[dict] = []
    for person in people:
        name = (person.get("name") or "").strip()
        blocked, block_reason = name_is_blocked(name)
        if blocked:
            person["send_status"] = "skipped_name"
            person["skip_reason"] = block_reason
            person["message_sent"] = "No"
            skipped.append(person)
            continue
        if recruiters_only:
            headline = (person.get("headline") or "").strip()
            if headline and not headline_signals_recruiting(headline):
                person["send_status"] = "skipped_not_recruiter"
                person["skip_reason"] = "Not recruiting/talent (headline filter)"
                person["message_sent"] = "No"
                skipped.append(person)
                continue
        kept.append(person)
    return kept, skipped


@dataclass(frozen=True)
class OutreachFilters:
    company: str
    role: str

    def format_kwargs(self, *, first_name: str = "there", resume_link: str = "") -> dict[str, str]:
        return {
            "first_name": first_name or "there",
            "resume_link": resume_link or "",
            "company": self.company or "the company",
            "role": self.role or "engineering",
        }

    def for_ai(self) -> dict[str, str]:
        return {"company": self.company, "role": self.role}
