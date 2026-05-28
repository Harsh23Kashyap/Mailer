"""OpenAI Vision: read LinkedIn search screenshots and draft copy-paste messages."""

from __future__ import annotations

import base64
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from linkedin.filters import OutreachFilters
from linkedin.prompt_style import LINKEDIN_DM_WRITING_RULES
from config import settings as config
from config import environment as p2

VISION_MODEL = p2.OPENAI_VISION_MODEL
VISION_FALLBACK_MODELS = ("gpt-4o-mini", "gpt-4.1-mini", "gpt-4o")


def _encode_image(path: Path) -> str:
    return base64.standard_b64encode(path.read_bytes()).decode("utf-8")


def analyze_search_screenshot(
    image_path: Path,
    *,
    batch_index: int,
    resume_link: str,
    company: str,
    role: str = "",
) -> list[dict[str, Any]]:
    if not p2.OPENAI_API_KEYS:
        raise RuntimeError("No OpenAI API keys. Set OPENAI_API_KEY in variables.env.")

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    b64 = _encode_image(image_path)
    filters = OutreachFilters(company=company, role=role)
    base_msg = config.OUTREACH_MSG_MAIN.format(**filters.format_kwargs(first_name="there", resume_link=resume_link))

    system = (
        f"You analyze LinkedIn people search result screenshots for {company} talent recruiter outreach. "
        "Candidate: Software Engineer II at Apple (ex PayPal, Cisco, startups). "
        f"Target: {filters.role} at {company}. "
        "Return ONLY valid JSON (no markdown fences): "
        '{"people":[{"name":"Full Name","headline":"title if visible","action":"message|connect|skip",'
        '"message":"ready-to-paste LinkedIn text"}]}. '
        "Message format: same as config/templates/ emails (Hi, SWE II at Apple, role at company, "
        "work focus line, • bullets macOS/incident/multi-agent AI, why company aligns, resume, signature). "
        "Rules: include resume link when action is message; connect under 300 chars; "
        "plain text, no markdown; no em dashes; "
        "do not invent names not visible; "
        "use action message if 1st/Message implied, connect if Connect visible, skip if unclear. "
        f"{LINKEDIN_DM_WRITING_RULES}"
    )
    user_text = (
        f"Company: {company}. Target role: {filters.role}. Batch {batch_index}. Resume link: {resume_link}\n"
        f"Base intent (match this structure per person):\n{base_msg[:1200]}"
    )

    models: list[str] = []
    for m in (VISION_MODEL, *VISION_FALLBACK_MODELS):
        if m and m not in models:
            models.append(m)

    last_err: Exception | None = None
    for model in models:
        try:
            resp = client.chat.completions.create(
                model=model,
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
                temperature=0.35,
                max_tokens=4000,
            )
            raw = (resp.choices[0].message.content or "").strip()
            if not raw or "can't help" in raw.lower() or "cannot help" in raw.lower():
                print(f"   Vision model {model} declined or returned empty; trying next...")
                continue
            people = _parse_people_json(raw)
            if people:
                if model != VISION_MODEL:
                    print(f"   Vision used model: {model}")
                return people
        except Exception as exc:
            last_err = exc
            print(f"   Vision model {model} failed: {exc}")
    if last_err:
        raise last_err
    raise ValueError("Vision returned no people from any model")


def _parse_people_json(raw: str) -> list[dict[str, Any]]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            raise ValueError(f"Could not parse vision JSON: {raw[:500]}") from None
        data = json.loads(m.group(0))

    people = data.get("people") if isinstance(data, dict) else data
    if not isinstance(people, list):
        raise ValueError(f"Unexpected vision response shape: {data!r}")
    out: list[dict[str, Any]] = []
    for p in people:
        if not isinstance(p, dict):
            continue
        name = str(p.get("name") or "").strip()
        if not name:
            continue
        msg = str(p.get("message") or "").strip()
        msg = msg.replace("\u2014", "-").replace("\u2013", "-")
        out.append(
            {
                "name": name,
                "headline": str(p.get("headline") or "").strip(),
                "action": str(p.get("action") or "message").strip().lower(),
                "message": msg,
            }
        )
    return out


def analyze_thread_for_recent_send(
    image_path: Path,
    *,
    recipient_name: str,
    days: int = 7,
) -> dict[str, Any]:
    """
    Vision check: skip send if the logged-in user already sent in this thread within `days`.
    Returns {"skip": bool, "reason": str, "last_outbound_days_ago": int|None, "confidence": str}.
    """
    if not p2.OPENAI_API_KEYS:
        raise RuntimeError("No OpenAI API keys for thread check.")

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    b64 = _encode_image(image_path)
    today = datetime.now().strftime("%Y-%m-%d (%A)")

    system = (
        "You analyze LinkedIn direct-message thread screenshots. "
        "The logged-in user is the account owner. Outbound = bubbles on the RIGHT or labeled You. "
        "Inbound from the recipient does NOT count as a reason to skip. "
        "Return ONLY valid JSON (no markdown): "
        '{"skip":true|false,"reason":"short explanation","last_outbound_days_ago":null|number,'
        '"confidence":"high|medium|low"}. '
        f"Set skip=true ONLY if you clearly see an OUTBOUND message from the user within the last {days} days "
        f"(relative to today {today}), with a readable timestamp (Today, Yesterday, 2d, etc.). "
        "Set last_outbound_days_ago to your best estimate for the newest outbound message. "
        "If the message area is blank/empty (header only, no bubbles), skip=false, confidence=high, reason=empty thread. "
        "If only inbound messages exist, skip=false. "
        "If you cannot see outbound timestamps clearly, skip=false, confidence=low. "
        "Never guess outbound sends from an empty or loading thread."
    )
    user_text = (
        f"Recipient: {recipient_name or 'unknown'}. "
        f"Window: do not send again if user messaged them in the last {days} days."
    )

    models: list[str] = []
    for m in (VISION_MODEL, *VISION_FALLBACK_MODELS):
        if m and m not in models:
            models.append(m)

    last_err: Exception | None = None
    for model in models:
        try:
            resp = client.chat.completions.create(
                model=model,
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
                temperature=0.1,
                max_tokens=500,
            )
            raw = (resp.choices[0].message.content or "").strip()
            if not raw:
                continue
            return _parse_thread_check_json(raw)
        except Exception as exc:
            last_err = exc
            print(f"   Thread vision model {model} failed: {exc}")
    if last_err:
        raise last_err
    raise ValueError("Thread vision returned empty")


def _parse_thread_check_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            raise ValueError(f"Could not parse thread check JSON: {raw[:400]}") from None
        data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError(f"Unexpected thread check shape: {data!r}")
    skip = bool(data.get("skip"))
    reason = str(data.get("reason") or "").strip()
    ago = data.get("last_outbound_days_ago")
    if ago is not None:
        try:
            ago = int(ago)
        except (TypeError, ValueError):
            ago = None
    confidence = str(data.get("confidence") or "medium").strip().lower()
    return {
        "skip": skip,
        "reason": reason,
        "last_outbound_days_ago": ago,
        "confidence": confidence,
    }
