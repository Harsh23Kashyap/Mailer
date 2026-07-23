"""OpenAI vision + text for ghosted re-engagement eligibility and message drafting."""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from linkedin.openai_vision import (
    CONNECT_VISION_MODELS,
    VISION_MODEL,
    _encode_image,
    _is_model_refusal,
)
from linkedin.prompt_style import LINKEDIN_DM_WRITING_RULES
from linkedin.reengage_dates import ghosted_eligibility_context
from linkedin.reengage_humanizer import humanize_reengage_message, sanitize_dashes
from linkedin.reengage_templates import (
    BANNED_PHRASES,
    ReengageTemplate,
    format_template,
    message_passes_tone_guard,
)
from config import settings as config
from config import environment as p2

REENGAGE_BANNED_INSTRUCTION = (
    "NEVER mention: jobs, referrals, resume, applications, hiring, openings, "
    "following up, circling back, checking in, bumping this thread."
)


def _parse_json_object(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    if _is_model_refusal(raw):
        raise ValueError("Vision model declined the request")
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            raise ValueError(f"Could not parse JSON: {raw[:400]}") from None
        data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError(f"Unexpected JSON shape: {data!r}")
    return data


def analyze_thread_for_reengage(
    image_path: Path,
    *,
    recipient_name: str,
    min_days: int = 7,
) -> dict[str, Any]:
    """
    Returns eligible=true only for ghosted outbound threads (no reply, old enough).
    """
    if not p2.OPENAI_API_KEYS:
        raise RuntimeError("No OpenAI API keys for re-engage thread check.")

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    b64 = _encode_image(image_path)
    date_rule = ghosted_eligibility_context(min_days)

    system = (
        "You analyze LinkedIn DM thread screenshots for a FOLLOW-UP when THEY GHOSTED YOU. "
        "Ghosted = YOU sent the last message, THEY did not reply after it, last activity on/before cutoff. "
        "'No reply since your message' means eligible=true, NOT a reason to skip. "
        "IGNORE the inbox sidebar timestamp; read dates ON the messages in the thread. "
        "The logged-in user will send a fresh curious question (NOT a job pitch). "
        "Return ONLY JSON: "
        '{"eligible":true|false,"reason":"short","last_outbound_days_ago":null|number,'
        '"last_message_from_me":true|false,"has_inbound_after_outbound":true|false,'
        '"skip_type":"none|active_recent|they_replied|declined|job_ask_recent|'
        'already_reengaged|ongoing_discussion|unclear",'
        '"confidence":"high|medium|low"}. '
        f"{date_rule} "
        "eligible=true ONLY when ALL hold: "
        "(1) Last visible message is from the logged-in user (right/You). "
        "(2) That message's date is on or before the cutoff date above. "
        "(3) Recipient has NOT replied after that outbound message (has_inbound_after_outbound=false). "
        "(4) No sign recipient declined or said not at company. "
        "(5) User has NOT already sent a curious question-style re-engage. "
        "(6) An OLD job/referral message from the user is OK if ghosted (no reply, on/before cutoff). "
        "The new message will be curious, not job-seeking. "
        f"Use skip_type job_ask_recent ONLY if the user's LAST outbound is job/referral "
        f"and was sent within the last {min_days} days. "
        "eligible=false if: they replied last, last activity is after the cutoff, "
        "ongoing back-and-forth, declined, already re-engaged, or job ask within {min_days}d."
    )

    user_text = (
        f"Recipient: {recipient_name or 'unknown'}. "
        "Should we follow up? (eligible=true if they ghosted you: your last message, "
        "no reply after it, dated on/before cutoff — even if that message mentioned jobs.)"
    )

    models: list[str] = []
    for m in CONNECT_VISION_MODELS:
        if m and m not in models:
            models.append(m)

    last_err: Exception | None = None
    for model in models:
        try:
            req: dict[str, Any] = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_text},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{b64}",
                                    "detail": "high",
                                },
                            },
                        ],
                    },
                ],
                "temperature": 0.15,
                "max_tokens": 800,
            }
            try:
                resp = client.chat.completions.create(
                    **req, response_format={"type": "json_object"}
                )
            except Exception:
                resp = client.chat.completions.create(**req)
            raw = (resp.choices[0].message.content or "").strip()
            if not raw:
                continue
            data = _parse_json_object(raw)
            return {
                "eligible": bool(data.get("eligible")),
                "reason": str(data.get("reason") or "").strip(),
                "last_outbound_days_ago": data.get("last_outbound_days_ago"),
                "last_message_from_me": bool(data.get("last_message_from_me")),
                "has_inbound_after_outbound": bool(
                    data.get("has_inbound_after_outbound")
                ),
                "skip_type": str(data.get("skip_type") or "none").strip().lower(),
                "confidence": str(data.get("confidence") or "medium")
                .strip()
                .lower(),
            }
        except Exception as exc:
            last_err = exc
            print(f"   Re-engage thread vision {model} failed: {exc}")
    if last_err:
        raise last_err
    return {
        "eligible": False,
        "reason": "Vision returned empty",
        "confidence": "low",
        "skip_type": "unclear",
    }


def _profile_context_block(prof: dict[str, Any]) -> str:
    parts = []
    if prof.get("who_summary"):
        parts.append(f"Who: {prof['who_summary']}")
    if prof.get("headline"):
        parts.append(f"Title: {prof['headline']}")
    if prof.get("company"):
        parts.append(f"Company: {prof['company']}")
    if prof.get("background_note"):
        parts.append(f"Background: {prof['background_note']}")
    if prof.get("personalization_hook"):
        parts.append(f"Hook: {prof['personalization_hook']}")
    return "\n".join(parts)


def draft_reengage_message(
    *,
    first_name: str,
    template: ReengageTemplate,
    headline: str = "",
    personalization_hint: str = "",
    profile_image_path: Path | None = None,
    profile_context: dict[str, Any] | None = None,
) -> str:
    """Draft from template + profile screenshot; humanize and strip dashes."""
    base = sanitize_dashes(format_template(template, first_name=first_name))
    prof = profile_context or {}

    if not p2.OPENAI_API_KEYS:
        return base

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    banned = ", ".join(BANNED_PHRASES[:12])
    ctx = _profile_context_block(prof) or f"Title: {headline or 'unknown'}"

    system = (
        "You write LinkedIn DMs that sound like a real person, not AI. "
        "Read the profile screenshot: identify who they are (role, company, background). "
        "Goal: one natural curious question to start a conversation. NOT job seeking. "
        f"{REENGAGE_BANNED_INSTRUCTION} "
        f"Never use: {banned}. "
        f"{LINKEDIN_DM_WRITING_RULES} "
        "Use the template's question theme but rewrite in your own words. "
        "Include ONE specific detail from their profile (company, team, or focus area). "
        "No em dashes, en dashes, or spaced hyphens as punctuation. "
        "No markdown. Short paragraphs like a normal DM."
    )

    user_parts = [
        f"First name: {first_name}",
        f"Profile context:\n{ctx}",
        f"Template skeleton (adapt, do not copy verbatim):\n{base}",
    ]
    if personalization_hint and not prof.get("personalization_hook"):
        user_parts.append(f"Extra hint: {personalization_hint}")

    user_text = "\n".join(user_parts)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_text},
    ]

    if profile_image_path and profile_image_path.exists():
        b64 = _encode_image(profile_image_path)
        messages[1] = {
            "role": "user",
            "content": [
                {"type": "text", "text": user_text},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{b64}", "detail": "high"},
                },
            ],
        }
    elif getattr(config, "REENGAGE_USE_PROFILE_VISION", True):
        print("   No profile screenshot; using template skeleton only.")

    try:
        resp = client.chat.completions.create(
            model=VISION_MODEL if profile_image_path else p2.OPENAI_MODEL,
            messages=messages,
            temperature=0.45,
            max_tokens=1200,
        )
        text = sanitize_dashes((resp.choices[0].message.content or "").strip())
        text = humanize_reengage_message(
            text,
            first_name=first_name,
            profile_context=ctx,
        )
        ok, reason = message_passes_tone_guard(text)
        if ok and len(text) > 80:
            return text
        if not ok:
            print(f"   Draft failed tone guard ({reason}); retrying humanizer on template.")
            text = humanize_reengage_message(
                base, first_name=first_name, profile_context=ctx
            )
            ok2, _ = message_passes_tone_guard(text)
            if ok2 and len(text) > 80:
                return text
    except Exception as exc:
        print(f"   Draft message OpenAI failed ({exc}); using template.")
    fallback = humanize_reengage_message(base, first_name=first_name, profile_context=ctx)
    return fallback if len(fallback) > 80 else base


def analyze_thread_text_for_reengage(
    thread_text: str,
    *,
    recipient_name: str,
    min_days: int = 7,
) -> dict[str, Any]:
    """Text-only ghost/reply check when vision is unclear or unavailable."""
    if not p2.OPENAI_API_KEYS:
        raise RuntimeError("No OpenAI API keys for re-engage thread check.")

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    date_rule = ghosted_eligibility_context(min_days)
    body = (thread_text or "").strip()
    if len(body) > 14000:
        body = body[-14000:]

    system = (
        "You analyze LinkedIn DM thread text for a FOLLOW-UP when THEY GHOSTED YOU. "
        "Ghosted = user sent last, recipient did not reply after, on/before cutoff. "
        "'No reply' means eligible=true. Read message order and any dates shown. "
        "Return ONLY JSON with the same schema as thread screenshot analysis: "
        '{"eligible":true|false,"reason":"short","last_outbound_days_ago":null|number,'
        '"last_message_from_me":true|false,"has_inbound_after_outbound":true|false,'
        '"skip_type":"none|active_recent|they_replied|declined|job_ask_recent|'
        'already_reengaged|ongoing_discussion|unclear",'
        '"confidence":"high|medium|low"}. '
        f"{date_rule} "
        "Apply the same eligible=true / eligible=false rules as thread screenshot analysis. "
        "Old ghosted job/referral outreach (before cutoff, no reply) is eligible=true."
    )

    user_text = (
        f"Recipient: {recipient_name or 'unknown'}.\n\n"
        f"Thread text:\n{body}"
    )

    resp = client.chat.completions.create(
        model=p2.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user_text},
        ],
        temperature=0.15,
        max_tokens=800,
        response_format={"type": "json_object"},
    )
    raw = (resp.choices[0].message.content or "").strip()
    data = _parse_json_object(raw)
    return {
        "eligible": bool(data.get("eligible")),
        "reason": str(data.get("reason") or "").strip(),
        "last_outbound_days_ago": data.get("last_outbound_days_ago"),
        "last_message_from_me": bool(data.get("last_message_from_me")),
        "has_inbound_after_outbound": bool(data.get("has_inbound_after_outbound")),
        "skip_type": str(data.get("skip_type") or "none").strip().lower(),
        "confidence": str(data.get("confidence") or "medium").strip().lower(),
    }


def analyze_profile_for_reengage(
    image_path: Path,
    *,
    recipient_name: str,
    headline_hint: str = "",
) -> dict[str, Any]:
    """Extract headline + one personalization hook; no job-seeking classification."""
    if not p2.OPENAI_API_KEYS:
        return {"headline": headline_hint, "personalization_hook": "", "send": True}

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    b64 = _encode_image(image_path)

    system = (
        "Read a LinkedIn profile screenshot. Identify who this person is from the photo, "
        "name, headline, company, and about section. "
        "Return ONLY JSON: "
        '{"send":true|false,"skip_reason":"","headline":"visible job title",'
        '"company":"current company or empty",'
        '"who_summary":"1 sentence: who they are professionally",'
        '"background_note":"one specific fact from profile (team, product, years, focus)",'
        '"personalization_hook":"one casual sentence to weave into a DM, or empty",'
        '"bucket_hint":"engineering_manager|senior_engineer|principal|recruiter|unknown"}. '
        "send=false only if clearly not engineering or recruiting professional. "
        f"{REENGAGE_BANNED_INSTRUCTION}"
    )

    user_text = f"Recipient: {recipient_name}. Headline hint: {headline_hint or 'unknown'}"

    try:
        resp = client.chat.completions.create(
            model=VISION_MODEL,
            messages=[
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_text},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64}", "detail": "high"},
                        },
                    ],
                },
            ],
            temperature=0.2,
            max_tokens=600,
            response_format={"type": "json_object"},
        )
        raw = (resp.choices[0].message.content or "").strip()
        data = _parse_json_object(raw)
        return {
            "send": bool(data.get("send", True)),
            "skip_reason": str(data.get("skip_reason") or "").strip(),
            "headline": str(data.get("headline") or headline_hint).strip(),
            "company": str(data.get("company") or "").strip(),
            "who_summary": str(data.get("who_summary") or "").strip(),
            "background_note": str(data.get("background_note") or "").strip(),
            "personalization_hook": str(data.get("personalization_hook") or "").strip(),
            "bucket_hint": str(data.get("bucket_hint") or "unknown").strip().lower(),
        }
    except Exception as exc:
        print(f"   Re-engage profile vision failed ({exc})")
        return {
            "send": True,
            "headline": headline_hint,
            "company": "",
            "who_summary": "",
            "background_note": "",
            "personalization_hook": "",
            "bucket_hint": "unknown",
        }
