"""Template buckets and rotation for ghosted re-engagement."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from config import settings as config
from config.templates import reengage as reengage_templates

BANNED_PHRASES = (
    "following up",
    "follow up",
    "follow-up",
    "circling back",
    "circle back",
    "just checking in",
    "checking in",
    "bumping this",
    "wanted to follow up",
    "looking for a job",
    "looking for jobs",
    "open to work",
    "referral",
    "referrals",
    "resume",
    "application",
    "apply for",
    "hiring for",
    "open position",
    "open role",
    "job opening",
)

JOB_ASK_MARKERS = (
    "referral",
    "resume",
    "apply",
    "application",
    "job opening",
    "open role",
    "hiring for",
    "position at",
    "opportunities at",
)

REENGAGE_MARKERS = (
    "random question",
    "been thinking about",
    "curious to hear your",
    "would love to hear your thoughts",
    "would love to hear your perspective",
    "from your perspective",
    "advising a younger engineer",
    "hiring process from the other side",
    "evaluating engineering talent",
)


@dataclass(frozen=True)
class ReengageTemplate:
    bucket: str
    template_id: str
    body: str


_TEMPLATES: dict[str, list[ReengageTemplate]] = {
    "engineering_manager": [
        ReengageTemplate(
            "engineering_manager",
            "em_primary",
            reengage_templates.REENGAGE_MSG_ENGINEERING_MANAGER,
        ),
        ReengageTemplate(
            "engineering_manager",
            "em_alt",
            reengage_templates.REENGAGE_MSG_ENGINEERING_LEADER_ALT,
        ),
    ],
    "senior_engineer": [
        ReengageTemplate(
            "senior_engineer",
            "senior_primary",
            reengage_templates.REENGAGE_MSG_SENIOR_ENGINEER,
        ),
    ],
    "principal": [
        ReengageTemplate(
            "principal",
            "principal_primary",
            reengage_templates.REENGAGE_MSG_PRINCIPAL_ENGINEER,
        ),
    ],
    "recruiter": [
        ReengageTemplate(
            "recruiter",
            "recruiter_primary",
            reengage_templates.REENGAGE_MSG_RECRUITER,
        ),
        ReengageTemplate(
            "recruiter",
            "recruiter_senior_alt",
            reengage_templates.REENGAGE_MSG_SENIOR_RECRUITER_ALT,
        ),
        ReengageTemplate(
            "recruiter",
            "recruiter_talent_alt",
            reengage_templates.REENGAGE_MSG_TALENT_PARTNER_ALT,
        ),
    ],
}


def _blob(*parts: str) -> str:
    return " ".join((p or "").strip().lower() for p in parts)


def classify_recipient_bucket(headline: str, *, preview: str = "") -> str:
    """
    Returns bucket id or 'skip_non_target' if headline does not match engineering/recruiting targets.
    """
    blob = _blob(headline, preview)

    recruiter_kw = list(getattr(config, "REENGAGE_RECRUITER_TITLE_KEYWORDS", [])) + list(
        getattr(config, "RECRUITER_TITLE_KEYWORDS", [])
    )
    eng_kw = list(getattr(config, "REENGAGE_ENGINEERING_TITLE_KEYWORDS", []))

    is_recruiter = any(k in blob for k in recruiter_kw)
    is_eng = any(k in blob for k in eng_kw)

    if not is_recruiter and not is_eng:
        return "skip_non_target"

    if is_recruiter and not is_eng:
        return "recruiter"
    if any(
        k in blob
        for k in (
            "engineering manager",
            "director of engineering",
            "vp engineering",
            "vp of engineering",
            "head of engineering",
            "senior engineering manager",
        )
    ):
        return "engineering_manager"
    if any(
        k in blob
        for k in (
            "principal",
            "distinguished",
            "staff engineer",
            "fellow",
        )
    ):
        return "principal"
    if is_eng:
        return "senior_engineer"
    if is_recruiter:
        return "recruiter"
    return "skip_non_target"


class TemplateRotator:
    def __init__(self) -> None:
        self._last_id: str | None = None

    def pick(self, bucket: str) -> ReengageTemplate | None:
        options = _TEMPLATES.get(bucket) or []
        if not options:
            return None
        pool = [t for t in options if t.template_id != self._last_id]
        if not pool:
            pool = options
        chosen = random.choice(pool)
        self._last_id = chosen.template_id
        return chosen


def format_template(template: ReengageTemplate, *, first_name: str) -> str:
    fn = (first_name or "there").strip() or "there"
    return template.body.format(first_name=fn)


def message_passes_tone_guard(message: str) -> tuple[bool, str]:
    from linkedin.reengage_humanizer import human_style_passes

    lower = (message or "").lower()
    for phrase in BANNED_PHRASES:
        if phrase in lower:
            return False, f"Banned phrase: {phrase}"
    if "drive.google.com" in lower or "resume link" in lower:
        return False, "Contains resume/job link language"
    ok, reason = human_style_passes(message)
    if not ok:
        return False, reason
    return True, ""


def thread_has_reengage_message(thread_text: str) -> bool:
    lower = (thread_text or "").lower()
    return any(m in lower for m in REENGAGE_MARKERS)


def outbound_has_recent_job_ask(thread_text: str) -> bool:
    """Heuristic: your messages in thread asked for jobs/referrals."""
    lower = (thread_text or "").lower()
    if "you:" not in lower and "you\n" not in lower:
        parts = lower.split("\n")
    else:
        parts = re.split(r"\byou\s*:", lower, flags=re.I)
    for part in parts[-3:]:
        if any(m in part for m in JOB_ASK_MARKERS):
            return True
    return any(m in lower for m in JOB_ASK_MARKERS)
