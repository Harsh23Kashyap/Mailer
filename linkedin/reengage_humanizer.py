"""Human-style checks and cleanup for re-engage DMs (no em dashes, plain voice)."""

from __future__ import annotations

import re

from linkedin.prompt_style import LINKEDIN_DM_WRITING_RULES
from config import environment as p2

# Extra AI tells common in re-engage drafts
AI_TELL_PHRASES = (
    "here's",
    "here is",
    "i wanted to reach out",
    "touch base",
    "hope this finds you well",
    "i'd be happy to",
    "great question",
    "additionally",
    "it's worth noting",
    "in order to",
    "delve",
    "landscape",
    "pivotal",
    "testament",
    "underscore",
    "showcase",
    "leverage",
    "foster",
    "seamless",
    "vibrant",
    "embark",
    "navigate",
    "realm",
    "tapestry",
    "i hope this helps",
    "let me know if",
    "feel free to",
)

DASH_PATTERN = re.compile(r"[\u2013\u2014\u2012]|(?:\s+-\s+)")


def sanitize_dashes(text: str) -> str:
    """Remove em/en dashes and spaced hyphen clause breaks."""
    if not text:
        return text
    out = text.replace("\u2014", ", ").replace("\u2013", ", ").replace("\u2012", ", ")
    out = DASH_PATTERN.sub(", ", out)
    out = re.sub(r",\s*,", ",", out)
    out = re.sub(r"\s+,", ",", out)
    out = re.sub(r"\s{2,}", " ", out)
    return out.strip()


def human_style_passes(message: str) -> tuple[bool, str]:
    lower = (message or "").lower()
    if DASH_PATTERN.search(message or ""):
        return False, "Contains dash or em dash"
    for phrase in AI_TELL_PHRASES:
        if phrase in lower:
            return False, f"AI tell: {phrase}"
    return True, ""


def humanize_reengage_message(
    message: str,
    *,
    first_name: str,
    profile_context: str = "",
) -> str:
    """Rule cleanup then optional OpenAI pass for natural LinkedIn tone."""
    text = sanitize_dashes((message or "").strip())
    if not text:
        return text

    ok, _ = human_style_passes(text)
    if ok and not p2.OPENAI_API_KEYS:
        return text

    if not p2.OPENAI_API_KEYS:
        return text

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    system = (
        "Rewrite a LinkedIn DM so it sounds like a real person wrote it in one pass. "
        "Keep the same curious question and intent. Do not add job asks or follow-up tone. "
        f"{LINKEDIN_DM_WRITING_RULES} "
        "STRICT: no em dashes, en dashes, or spaced hyphens as punctuation (no ' - '). "
        "Use commas or periods instead. Keep greeting with the given first name. "
        "Return ONLY the message body, no quotes or preamble."
    )
    user = f"First name: {first_name}\n"
    if profile_context:
        user += f"Who they are (from profile):\n{profile_context}\n\n"
    user += f"Draft to humanize:\n{text}"

    try:
        resp = client.chat.completions.create(
            model=p2.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.4,
            max_tokens=1200,
        )
        out = sanitize_dashes((resp.choices[0].message.content or "").strip())
        if len(out) > 60:
            return out
    except Exception as exc:
        print(f"   Humanizer pass failed ({exc}); using sanitized draft.")
    return text
