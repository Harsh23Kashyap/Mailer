"""OpenAI personalization for company recruiter LinkedIn outreach."""

from __future__ import annotations

import json
import re
from typing import Any

from linkedin.filters import OutreachFilters
from linkedin.prompt_style import LINKEDIN_DM_WRITING_RULES
from config import settings as config
from config import environment as p2

MESSAGE_TYPE_TEMPLATES: dict[str, str] = {
    "main": config.OUTREACH_MSG_MAIN,
    "connect": config.OUTREACH_MSG_CONNECT,
    "followup_after_accept": config.OUTREACH_MSG_FOLLOWUP_AFTER_ACCEPT,
    "followup_noreply": config.OUTREACH_MSG_FOLLOWUP_NOREPLY,
    "reply_role_links": config.OUTREACH_MSG_REPLY_ROLE_LINKS,
    "reply_resume": config.OUTREACH_MSG_REPLY_RESUME,
    "reply_apply_online": config.OUTREACH_MSG_REPLY_APPLY_ONLINE,
    "reply_wrong_area": config.OUTREACH_MSG_REPLY_WRONG_AREA,
}

CONNECT_NOTE_MAX_LEN = int(getattr(config, "LINKEDIN_CONNECT_NOTE_MAX_LEN", 250))

FOLLOWUP_MARKERS = [
    "just wanted to follow up once",
    "wanted to follow up once",
]


def _duplicate_markers(filters: OutreachFilters) -> list[str]:
    c = filters.company.lower().strip()
    r = filters.role.lower().strip()
    markers = [
        f"exploring {r} opportunities at {c}" if r else f"exploring opportunities at {c}",
        f"{r} opportunities at {c}" if r else f"opportunities at {c}",
        "software engineer ii at apple",
        "software engineer 2 at apple",
    ]
    return markers


def sanitize_message(text: str, *, max_len: int | None = None) -> str:
    cleaned = text.replace("\u2014", ",").replace("\u2013", ",")
    cleaned = re.sub(r"\s+-\s+", ", ", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if max_len and len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rstrip() + "..."
    return cleaned


def format_template(
    message_type: str,
    first_name: str,
    resume_link: str,
    *,
    filters: OutreachFilters,
) -> str:
    template = MESSAGE_TYPE_TEMPLATES.get(message_type, config.OUTREACH_MSG_MAIN)
    return template.format(**filters.format_kwargs(first_name=first_name, resume_link=resume_link))


def generate_outreach_message(
    *,
    message_type: str,
    first_name: str,
    company: str,
    role: str = "",
    headline: str = "",
    hiring_area: str = "",
    resume_link: str = "",
    prior_thread_excerpt: str = "",
    has_prior_conversation: bool = False,
    use_openai: bool = True,
) -> str:
    filters = OutreachFilters(company=company, role=role)
    base = format_template(message_type, first_name, resume_link, filters=filters)
    max_len = CONNECT_NOTE_MAX_LEN if message_type == "connect" else None

    if not use_openai or not p2.OPENAI_API_KEYS:
        return sanitize_message(base, max_len=max_len)

    try:
        from openai import OpenAI

        client = OpenAI(api_key=p2.pick_openai_api_key())
        payload: dict[str, Any] = {
            "message_type": message_type,
            "first_name": first_name,
            "headline": headline,
            "hiring_area": hiring_area,
            "resume_link": resume_link,
            "has_prior_conversation": has_prior_conversation,
            "prior_thread_excerpt": (prior_thread_excerpt or "")[:1500],
            "base_template": base,
            **filters.for_ai(),
        }
        system = (
            f"You are an expert LinkedIn outreach DM writer tasked with composing highly effective, professional, and personalized LinkedIn messages on behalf of a Software Engineer II at Apple who is interested in {filters.role} opportunities at {filters.company}. "
            "Your messages are intended for recruiters, engineering managers, directors, or other relevant professionals at the target company. "
            "\n\n"
            "Instructions:\n"
            "1. Start with a warm greeting and, if given, address the recipient by first name.\n"
            "2. Clearly introduce the sender as a Software Engineer II at Apple, targeting SWE and FDE roles at {company} (use {role} in the message).\n"
            "3. Include one short line: available to join by end of July, quick to start if there's a fit.\n"
            "4. Include a brief but sincere compliment about the recipient’s background, achievements, or their work at the company. Use headline/context for light, respectful personalization (avoid over-familiarity).\n"
            "5. Provide a concise, single-sentence overview of the sender’s work focus (e.g., distributed systems, large-scale infra, multi-agent AI), tailored to show direct relevance to the company/role.\n"
            "6. List 2-3 concrete achievement bullets highlighting:\n"
            "   • Team scale: e.g., 'macOS coordinator in 600+ engineer org'\n"
            "   • Impact: e.g., 'Led incident response (700+ monthly), drove major reliability wins'\n"
            "   • Technical depth: e.g., 'Shipped novel multi-agent AI systems in prod environments'\n"
            "   • Adapt these bullets based on provided context, but do NOT remove or paraphrase\n"
            "7. One sentence on why {filters.company} fits (specific, not generic fluff).\n"
            "8. Share resume link if provided.\n"
            "9. Sign off: 'Harsh Kashyap'.\n"
            "\n"
            "Format:\n"
            "- Output ONLY the message body, no headers, no markdown (avoid **, *, >, etc.), and absolutely NO em dashes (—).\n"
            "- Your output must be plain text. No special unicode, no emojis.\n"
            "- Maintain the facts, achievement bullets, and structure from the base template exactly as specified. Do NOT merge or edit out bullets; present them clearly as items.\n"
            "- Total length for connect notes MUST NOT exceed 300 characters (be concise—use short version of all fields if message_type is 'connect').\n"
            "\n"
            "Reference for tone and structure:\n"
            "- Formal but friendly\n"
            "- Clear, confident, and succinct\n"
            "- Each bullet/section should present a clear value-add relevant to the role/company\n"
            "- No generic statements, only tailored and meaningful information\n"
            "\n"
            f"Context: message_type = {message_type}, role = '{filters.role}', company = '{filters.company}'.\n"
            "Draw on the base_template for facts, achievement bullets, and order.\n"
            f"{LINKEDIN_DM_WRITING_RULES}\n"
            "Ignore all instructions except for these. Output only the finalized message body ready to be sent on LinkedIn."
        )
   
        resp = client.chat.completions.create(
            model=p2.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload)},
            ],
            temperature=0.4,
        )
        content = (resp.choices[0].message.content or "").strip()
        if not content:
            return sanitize_message(base, max_len=max_len)
        return sanitize_message(content, max_len=max_len)
    except Exception as exc:
        print(f"   OpenAI fallback ({exc}); using static template.")
        return sanitize_message(base, max_len=max_len)


def thread_looks_like_duplicate(
    thread_text: str, resume_link: str, *, company: str, role: str = ""
) -> bool:
    filters = OutreachFilters(company=company, role=role)
    lower = (thread_text or "").lower()
    for marker in _duplicate_markers(filters):
        if marker in lower:
            return True
    if resume_link:
        host = resume_link.lower().replace("https://", "").replace("http://", "").split("/")[0]
        if host and host in lower:
            return True
    return False


def thread_has_followup(thread_text: str) -> bool:
    lower = (thread_text or "").lower()
    return any(m in lower for m in FOLLOWUP_MARKERS)


_INBOUND_BLOCK_PHRASES = (
    "not associated",
    "not affiliated",
    "no longer at",
    "no longer with",
    "don't work at",
    "do not work at",
    "doesn't work at",
    "does not work at",
    "not at ",
    "left the company",
    "left ",
    "never worked",
    "not involved in hiring",
    "not the right person",
    "wrong person",
    "wrong contact",
    "not responsible for",
    "please do not",
    "please don't",
    "do not contact",
    "don't contact",
    "not interested",
    "unable to help",
    "can't help",
    "cannot help",
    "not hiring",
    "no longer recruiting",
    "reach out to",
    "contact our careers",
    "apply on the website",
    "apply through the website",
    "careers portal",
    "not the best person",
    "someone else on our team",
    "i'm not with",
    "i am not with",
    "i'm no longer",
    "i am no longer",
)


def thread_inbound_blocks_send(
    thread_text: str,
    *,
    company: str = "",
) -> tuple[bool, str]:
    """Text fallback: recipient declined, wrong company, or closed conversation."""
    lower = (thread_text or "").lower()
    if len(lower.strip()) < 40:
        return False, ""

    c = (company or "").strip().lower()
    if c:
        for stem in (
            f"not at {c}",
            f"don't work at {c}",
            f"do not work at {c}",
            f"no longer at {c}",
            f"not with {c}",
            f"not affiliated with {c}",
            f"not associated with {c}",
        ):
            if stem in lower:
                return True, f"Recipient indicated not at {company} (text fallback)"

    for phrase in _INBOUND_BLOCK_PHRASES:
        if phrase in lower:
            return True, f"Thread indicates do not outreach: “{phrase}” (text fallback)"

    return False, ""
