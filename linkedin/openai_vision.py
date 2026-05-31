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
# Mini models first for search-batch OCR (fewer refusals than gpt-4o on UI screenshots).
CONNECT_VISION_MODELS = ("gpt-4o-mini", "gpt-4.1-mini", "gpt-4o", VISION_MODEL)


def _is_model_refusal(raw: str) -> bool:
    lower = (raw or "").strip().lower()
    return any(
        p in lower
        for p in (
            "i can't assist",
            "i cannot assist",
            "i'm sorry",
            "i am sorry",
            "unable to help",
            "can't help with that",
            "cannot help with that",
            "not able to assist",
        )
    )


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


def _connect_note_max_len() -> int:
    return int(getattr(config, "LINKEDIN_CONNECT_NOTE_MAX_LEN", 250))


def analyze_search_screenshot_connect(
    image_path: Path,
    *,
    batch_index: int,
    company: str,
    position: str = "",
    role: str = "",
) -> list[dict[str, Any]]:
    """Vision: people with Connect visible → short general connection note (≤250 chars)."""
    if not p2.OPENAI_API_KEYS:
        raise RuntimeError("No OpenAI API keys. Set OPENAI_API_KEY in variables.env.")

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    b64 = _encode_image(image_path)
    filters = OutreachFilters(company=company, role=role or "engineering")
    max_len = _connect_note_max_len()
    base_connect = config.OUTREACH_MSG_CONNECT.format(
        **filters.format_kwargs(first_name="there", resume_link="")
    )

    system = (
        "You help read a job seeker's own LinkedIn People search results page (screenshot) "
        "and list who shows a Connect button. This is standard professional networking UI text extraction. "
        f"Target employer on the search: {company}. Search keywords: {position or filters.role}. "
        "Return ONLY valid JSON (no markdown, no prose outside JSON): "
        '{"people":[{"name":"Full Name","headline":"job title if visible","action":"connect|skip",'
        f'"message":"short connection note under {max_len} characters"}}]}}. '
        "Rules: "
        "1) action=connect only when that row clearly shows Connect (not only Message, not Pending). "
        "2) action=skip for Message-only, Pending, Following, or unclear rows. "
        "3) message: brief polite note for rows with action=connect. Use first name from the visible name. "
        f"Example tone: Hi {{first_name}}, I'm a Software Engineer II at Apple exploring {filters.role} "
        f"roles at {company}. Would love to connect. "
        "4) Use only names and titles visible in the image. "
        "5) If no Connect buttons are visible, return {\"people\":[]}. "
        f"{LINKEDIN_DM_WRITING_RULES}"
    )
    user_text = (
        f"Company: {company}\n"
        f"Position/title searched: {position}\n"
        f"Target engineering role: {filters.role}\n"
        f"Batch: {batch_index}\n"
        f"Example connect note:\n{base_connect}\n"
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
                                "image_url": {"url": f"data:image/png;base64,{b64}", "detail": "high"},
                            },
                        ],
                    },
                ],
                "temperature": 0.2,
                "max_tokens": 2000,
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
            people = _parse_people_json(raw)
            max_len = _connect_note_max_len()
            for p in people:
                p["action"] = "connect" if p.get("action") != "skip" else "skip"
                msg = (p.get("message") or "")[:max_len].strip()
                p["message"] = msg
                if p["action"] == "connect" and not msg:
                    fn = (p.get("name") or "there").split()[0]
                    p["message"] = (
                        f"Hi {fn}, I'm a Software Engineer II at Apple exploring "
                        f"{filters.role} opportunities at {company}. Would love to connect."
                    )[:max_len]
            people = [p for p in people if p.get("action") == "connect" and p.get("message")]
            if people:
                if model != CONNECT_VISION_MODELS[0]:
                    print(f"   Connect vision used model: {model}")
                return people
        except Exception as exc:
            last_err = exc
            msg = str(exc)
            if "declined" in msg.lower() or "can't assist" in msg.lower():
                print(f"   Connect vision model {model} declined; trying next model...")
            else:
                print(f"   Connect vision model {model} failed: {exc}")
    if last_err:
        raise last_err
    return []


def _parse_people_json(raw: str) -> list[dict[str, Any]]:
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
            if _is_model_refusal(raw):
                raise ValueError("Vision model declined the request") from None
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
    company: str = "",
    role: str = "",
) -> dict[str, Any]:
    """
    Vision check: skip send when thread history says we should not contact again.
    Returns skip, reason, last_outbound_days_ago, confidence, skip_type.
    """
    if not p2.OPENAI_API_KEYS:
        raise RuntimeError("No OpenAI API keys for thread check.")

    from openai import OpenAI

    client = OpenAI(api_key=p2.pick_openai_api_key())
    b64 = _encode_image(image_path)
    today = datetime.now().strftime("%Y-%m-%d (%A)")
    company = (company or "").strip()
    role = (role or "").strip()

    system = (
        "You analyze LinkedIn direct-message thread screenshots before the user sends a new outreach DM. "
        "The logged-in account owner is the SENDER. Outbound = bubbles on the RIGHT or labeled You/Sent. "
        "Inbound = LEFT or from the recipient. "
        "Return ONLY valid JSON (no markdown): "
        '{"skip":true|false,"skip_type":"none|recent_outbound|duplicate_outreach|not_at_company|'
        'not_associated|wrong_contact|recipient_declined|do_not_contact|conversation_closed|unclear",'
        '"reason":"short explanation","last_outbound_days_ago":null|number,'
        '"confidence":"high|medium|low"}. '
        f"Today is {today}. Target company for this outreach: {company or 'unknown'}. "
        f"Target role: {role or 'unknown'}. "
        "Set skip=true when ANY of these apply (pick the best skip_type): "
        f"1) recent_outbound — SENDER clearly sent a message in the last {days} days "
        "(readable timestamp: Today, Yesterday, Nd, date). Set last_outbound_days_ago. "
        "2) duplicate_outreach — SENDER already sent a similar recruiting pitch (same company/role/resume) "
        "even if older than the window; do not double-message. "
        "3) not_at_company / not_associated — RECIPIENT says they are NOT at the target company, "
        "not affiliated, left, never worked there, or wrong company (e.g. 'I am not at Adobe', "
        "'I don't work at Palantir', 'no longer with the company'). "
        "4) wrong_contact — RECIPIENT says wrong person, wrong team, not involved in hiring, "
        "contact someone else, or role/area mismatch for our ask. "
        "5) recipient_declined — RECIPIENT declines to help, not interested, can't assist, "
        "apply only via careers portal with no invitation to DM again, or polite rejection. "
        "6) do_not_contact — RECIPIENT asks not to be contacted again. "
        "7) conversation_closed — thread clearly ended (thanks, goodbye, acknowledged, no reply needed). "
        "Rules: "
        "- Inbound-only threads with no blockers above → skip=false, skip_type=none. "
        "- Empty/loading thread (header only, no bubbles) → skip=false, confidence=high, reason=empty thread. "
        "- If you see blockers but text is blurry → skip=false, skip_type=unclear, confidence=low. "
        "- Never invent messages not visible in the screenshot. "
        "- Recent inbound without decline is NOT a skip unless combined with rules above."
    )
    user_text = (
        f"Recipient: {recipient_name or 'unknown'}. "
        f"Target company: {company or 'unknown'}. Target role: {role or 'unknown'}. "
        f"Do not send if SENDER messaged within {days} days OR thread shows we should stop outreach."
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
    skip_type = str(data.get("skip_type") or "none").strip().lower()
    if skip and skip_type == "none":
        skip_type = "recent_outbound"
    return {
        "skip": skip,
        "reason": reason,
        "last_outbound_days_ago": ago,
        "confidence": confidence,
        "skip_type": skip_type,
    }
