"""Profile screenshot + ChatGPT: skip/send decision and personalized message."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from playwright.sync_api import Page

from linkedin.browser_session import sleep
from linkedin.filters import OutreachFilters
from linkedin.message_composer import fixed_sleep
from linkedin.prompt_style import LINKEDIN_DM_WRITING_RULES
from linkedin.openai_vision import VISION_FALLBACK_MODELS, VISION_MODEL, _encode_image
from config import settings as config
from config import environment as p2

PROFILE_PANEL_SELECTORS = [
    "main section.artdeco-card",
    "main .pv-top-card",
    "main",
]

SKIP_OPEN_TO_WORK = True

# Extra signals beyond RECRUITER_TITLE_KEYWORDS for post-vision override
_RECRUITING_SIGNALS_EXTRA = (
    "hiring manager",
    "engineering manager",
    "people partner",
    "hr ",
    " hr,",
    "director of recruiting",
    "talent"
)


def _recruiting_signals_blob(*parts: str) -> str:
    return " ".join((p or "").strip() for p in parts).lower()


def _text_signals_recruiting(*parts: str) -> bool:
    blob = _recruiting_signals_blob(*parts)
    if not blob:
        return False
    keywords = list(getattr(config, "RECRUITER_TITLE_KEYWORDS", [])) + list(
        _RECRUITING_SIGNALS_EXTRA
    )
    return any(k in blob for k in keywords)


def _candidate_brief() -> str:
    return getattr(
        config,
        "OUTREACH_CANDIDATE_BRIEF",
        (
            "Harsh Kashyap, Software Engineer II at Apple (ex PayPal, Cisco). "
            "Backend, distributed systems, platform tooling, production-scale engineering. "
            "Startup experience: Licious, Tata 1mg. "
            "Key wins: macOS tool for 600+ engineers (~$720K/yr savings); "
            "incident system 700+ issues/month across 8 teams; "
            "multi-agent AI (56 agents, 100K+ lines C/C++, LTE cycle ~3.5y → ~6mo)."
        ),
    )


def _message_skeleton(filters: OutreachFilters, *, first_name: str, resume_link: str) -> str:
    return config.OUTREACH_MSG_MAIN.format(
        **filters.format_kwargs(first_name=first_name, resume_link=resume_link)
    )


def capture_profile_screenshot(page: Page, output_dir: Path, name: str) -> Path | None:
    """Screenshot visible profile header/about (before opening Message)."""
    out = output_dir / "profile_checks"
    out.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^\w]+", "_", (name or "unknown").strip()).strip("_")[:40] or "unknown"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = out / f"profile_{slug}_{stamp}.png"

    try:
        page.evaluate("window.scrollTo(0, 0)")
        sleep(0.4, 0.8)
    except Exception:
        pass
    fixed_sleep(0.8)

    for sel in PROFILE_PANEL_SELECTORS:
        loc = page.locator(sel).first
        if not loc.count():
            continue
        try:
            loc.screenshot(path=str(path), timeout=8000)
            print(f"   Profile screenshot: {path.name}")
            return path
        except Exception:
            continue

    try:
        page.screenshot(path=str(path), full_page=False)
        print(f"   Profile screenshot (viewport): {path.name}")
        return path
    except Exception as exc:
        print(f"   Profile screenshot failed: {exc}")
        return None


def analyze_profile_for_outreach(
    image_path: Path,
    *,
    recipient_name: str,
    company: str,
    role: str = "",
    headline_hint: str = "",
    resume_link: str = "",
    first_name: str = "",
) -> dict[str, Any]:
    """
    Decide send/skip and draft message from a LinkedIn profile screenshot.
    Returns dict with send, skip_reason, open_to_work, contact_type, message, action, etc.
    """
    if not p2.OPENAI_API_KEYS:
        raise RuntimeError("No OpenAI API keys for profile vision.")

    from openai import OpenAI

    filters = OutreachFilters(company=company, role=role)
    fn = first_name or (recipient_name.split()[0] if recipient_name else "there")
    skeleton = _message_skeleton(filters, first_name=fn, resume_link=resume_link)
    brief = _candidate_brief()

    recruiting_examples = ", ".join(
        getattr(config, "RECRUITER_TITLE_KEYWORDS", [])[:12]
    )

    system = (
        "You analyze a LinkedIn profile SCREENSHOT of the RECIPIENT (person we may message). "
        "Return ONLY valid JSON (no markdown): "
        "{"
        '"send":true|false,'
        '"skip_reason":"",'
        '"open_to_work":true|false,'
        '"contact_type":"recruiter|engineering_manager|hr|talent_acquisition|hiring_manager|'
        'engineering_leader|other|candidate|unknown",'
        '"contact_type_detail":"exact headline fragment visible e.g. Human Resources, Technical Recruiting",'
        '"confidence":"high|medium|low",'
        '"personalization_hook":"one specific sentence referencing visible profile facts only",'
        '"action":"message|connect|skip",'
        '"message":"full ready-to-paste LinkedIn DM if send or connect; empty if skip"'
        "}. "
        "CRITICAL — RECIPIENT vs SENDER: "
        "The screenshot is the RECIPIENT. A separate block describes the SENDER (job seeker writing the DM). "
        "The sender being a job seeker does NOT make the recipient a candidate. "
        "NEVER set contact_type=candidate because the sender wants a job. "
        "NEVER skip with reasons like 'not seeking opportunities' or 'job seeker' — that describes "
        "the SENDER, not the recipient. Recruiters and talent acquisition leaders are send=true. "
        "contact_type=candidate ONLY when the RECIPIENT's own visible headline/role shows THEY are "
        "job hunting (e.g. 'Open to work', 'Seeking opportunities', 'Open to roles', career-break "
        "job seeker with no recruiting/HR title). "
        "RECIPIENT = send=true when headline, experience, or About shows recruiting/talent/HR/hiring, "
        f"including: {recruiting_examples}, Human Resources, Technical Recruiting, Talent Partner, "
        "People Operations, Staffing, Sourcer, Hiring Manager, Engineering Manager who hires engineers. "
        "If 'Headline hint from search' lists HR, recruiting, or talent — treat as strong send=true "
        "unless Open to Work badge is on this person. "
        "HARD RULES (order): "
        "1) Open to Work ONLY if the RECIPIENT's own headline/about shows they are job hunting — "
        "not ads, not 'People also viewed', not sidebar. "
        "If headline is recruiter/talent acquisition/HR/technical recruiting, set open_to_work=false "
        "and send=true (recruiters often sit next to Open-to-Work UI noise). "
        "2) RECIPIENT is job seeker (not hiring): send=false, contact_type=candidate — "
        "do NOT apply if they work in HR, recruiting, talent acquisition, or technical recruiting. "
        "3) RECIPIENT clearly not at target company and not in talent/hiring: send=false. "
        "4) send=true: PLAIN TEXT message matching REQUIRED STRUCTURE; weave personalization_hook; "
        "no invented facts. "
        "5) contact_type from RECIPIENT headline only. "
        "6) Professional, warm tone. No em dashes. No markdown. "
        "7) Connect-only: message under 300 chars. "
        "8) Unreadable screenshot: send=false, confidence=low. "
        f"9) MESSAGE + personalization_hook: {LINKEDIN_DM_WRITING_RULES}"
    )

    hint = headline_hint or "unknown"
    hint_note = ""
    if _text_signals_recruiting(hint):
        hint_note = (
            "\nNOTE: Headline hint signals recruiting/HR/talent — default send=true "
            "unless Open to Work on recipient.\n"
        )

    user_text = (
        f"Target company: {filters.company}\n"
        f"Target role we want: {filters.role}\n"
        f"Recipient name (person in screenshot): {recipient_name}\n"
        f"Headline hint from search (trust if matches screenshot): {hint}\n"
        f"{hint_note}"
        f"Resume link: {resume_link}\n\n"
        f"SENDER facts (for DM body only — NOT the person in the screenshot):\n{brief}\n\n"
        f"REQUIRED MESSAGE STRUCTURE (keep all sections; personalize opening or one bridge line only):\n"
        f"{skeleton}\n"
    )

    client = OpenAI(api_key=p2.pick_openai_api_key())
    b64 = _encode_image(image_path)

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
                temperature=0.25,
                max_tokens=2000,
            )
            raw = (resp.choices[0].message.content or "").strip()
            if not raw:
                continue
            return _parse_profile_json(raw, headline_hint=headline_hint)
        except Exception as exc:
            last_err = exc
            print(f"   Profile vision model {model} failed: {exc}")
    if last_err:
        raise last_err
    raise ValueError("Profile vision returned empty")


def _parse_profile_json(raw: str, *, headline_hint: str = "") -> dict[str, Any]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    import json

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            raise ValueError(f"Could not parse profile vision JSON: {raw[:400]}") from None
        data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError(f"Unexpected profile vision shape: {data!r}")

    send = bool(data.get("send"))
    open_to_work = bool(data.get("open_to_work"))
    contact_type = str(data.get("contact_type") or "unknown").strip().lower()
    contact_detail = str(data.get("contact_type_detail") or "").strip()
    skip_reason = str(data.get("skip_reason") or "").strip()

    if open_to_work and SKIP_OPEN_TO_WORK:
        if _text_signals_recruiting(headline_hint, contact_detail) and contact_type != "candidate":
            open_to_work = False
            data["open_to_work"] = False
            send = True
            data["send"] = True
            data["action"] = "message"
            data["skip_reason"] = ""
            print(
                "   Profile vision: Open to Work ignored (recruiting/talent role)"
            )
        else:
            send = False
            data["send"] = False
            data["action"] = "skip"
            if not data.get("skip_reason"):
                data["skip_reason"] = "Open to Work on profile"
    elif not send and not open_to_work and _text_signals_recruiting(
        headline_hint, contact_detail
    ):
        skip_l = skip_reason.lower()
        confused_sender_skip = any(
            p in skip_l
            for p in (
                "not seeking",
                "seeking opportunit",
                "job seeker",
                "looking for opportunit",
                "candidate profile",
                "not a recruiter",
            )
        ) or ("recruiter" in skip_l and "seeking" in skip_l)
        wrong_type = contact_type in ("candidate", "other", "unknown")
        if confused_sender_skip or (
            wrong_type and _text_signals_recruiting(contact_detail)
        ):
            send = True
            data["send"] = True
            data["action"] = "message"
            data["skip_reason"] = ""
            if contact_type in ("candidate", "other", "unknown"):
                data["contact_type"] = (
                    "hr"
                    if "human resource" in _recruiting_signals_blob(headline_hint, contact_detail)
                    else "talent_acquisition"
                )
            print(
                "   Profile vision: overridden confused skip "
                f"({contact_detail[:80] or headline_hint[:80]})"
            )

    message = str(data.get("message") or "").strip()
    message = message.replace("\u2014", ",").replace("\u2013", ",")
    action = str(data.get("action") or ("message" if send else "skip")).strip().lower()
    if not send:
        action = "skip"

    return {
        "send": send,
        "skip_reason": str(data.get("skip_reason") or "").strip(),
        "open_to_work": open_to_work,
        "contact_type": str(data.get("contact_type") or "unknown").strip(),
        "contact_type_detail": str(data.get("contact_type_detail") or "").strip(),
        "confidence": str(data.get("confidence") or "medium").strip().lower(),
        "personalization_hook": str(data.get("personalization_hook") or "").strip(),
        "action": action,
        "message": message,
    }


def evaluate_profile_before_send(
    page: Page,
    *,
    name: str,
    output_dir: Path,
    company: str,
    role: str = "",
    headline: str = "",
    resume_link: str = "",
) -> dict[str, Any]:
    """
    Screenshot profile + vision. On failure returns send=True with empty message (caller uses template).
    """
    shot = capture_profile_screenshot(page, output_dir, name)
    if not shot:
        return {"send": True, "message": "", "action": "message", "skip_reason": "", "vision_used": False}

    first = name.split()[0] if name else "there"
    try:
        print(f"   ChatGPT profile check for {name}...")
        result = analyze_profile_for_outreach(
            shot,
            recipient_name=name,
            company=company,
            role=role,
            headline_hint=headline,
            resume_link=resume_link or p2.RESUME_LINK or "",
            first_name=first,
        )
        result["vision_used"] = True
        return result
    except Exception as exc:
        print(f"   Profile vision failed ({exc}); will use template message.")
        return {"send": True, "message": "", "action": "message", "skip_reason": "", "vision_used": False}
