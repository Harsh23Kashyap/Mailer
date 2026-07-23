"""Paths, env loading, API keys, and pacing constants. Secrets live in variables.env."""

from __future__ import annotations

import os
import random
from pathlib import Path

from dotenv import load_dotenv

# Optional: load variables.env

USE_DOTENV = True

PROJECT_ROOT = Path(__file__).resolve().parents[1]  # Mailer/
REPO_ROOT = PROJECT_ROOT.parent  # Mailer2/

def _env(key: str, default: str = "") -> str:
    """Prefer non-empty value; dotenv may set empty strings from blank keys."""
    val = (os.getenv(key) or "").strip().strip('"').strip("'")
    return val if val else default


if USE_DOTENV:
    for _env_path in (REPO_ROOT / "variables.env", PROJECT_ROOT / "variables.env"):
        if _env_path.exists():
            # override=True: variables.env beats stale shell exports (e.g. old OPENAI_API_KEY)
            load_dotenv(_env_path, override=True)  # later paths win over earlier

# Gmail credentials (set in variables.env)

SENDER_EMAIL = _env("SENDER_EMAIL")
PASSWORD_EMAIL = _env("PASSWORD_EMAIL")
RESUME_LINK = _env("RESUME_LINK")
RESUME_LINK_AIRBNB = _env("RESUME_LINK_AIRBNB")
_resume_path_raw = _env("RESUME_PATH")
RESUME_PATH = (
    Path(_resume_path_raw).expanduser().resolve()
    if _resume_path_raw
    else (PROJECT_ROOT / "data" / "resumes" / "Harsh_Kashyap_v10.pdf")
)

# LinkedIn (for connection-request automation)
LINKEDIN_EMAIL = _env("LINKEDIN_EMAIL")
LINKEDIN_PASSWORD = _env("LINKEDIN_PASSWORD")
LINKEDIN_CONNECTION_DELAY_MIN_SECONDS = 4
LINKEDIN_CONNECTION_DELAY_MAX_SECONDS = 12
LINKEDIN_MAX_CONNECTIONS_PER_PAGE = 5  # safety cap per page to avoid rate limits

# LinkedIn anti-ban: random delays (min, max seconds)
LINKEDIN_SEARCH_WAIT_MIN = 8
LINKEDIN_SEARCH_WAIT_MAX = 18
LINKEDIN_PAGE_BEFORE_SCROLL_MIN = 1.5
LINKEDIN_PAGE_BEFORE_SCROLL_MAX = 4.0
LINKEDIN_SCROLL_PAUSE_MIN = 0.8
LINKEDIN_SCROLL_PAUSE_MAX = 2.5
LINKEDIN_BEFORE_CLICK_MIN = 0.3
LINKEDIN_BEFORE_CLICK_MAX = 1.2
LINKEDIN_NEXT_PAGE_WAIT_MIN = 3
LINKEDIN_NEXT_PAGE_WAIT_MAX = 7
LINKEDIN_BETWEEN_SEARCHES_MIN = 15  # break between different (position, company) runs
LINKEDIN_BETWEEN_SEARCHES_MAX = 45
LINKEDIN_MESSAGE_DELAY_MIN = 5
LINKEDIN_MESSAGE_DELAY_MAX = 14
LINKEDIN_MODAL_WAIT_MIN = 3
LINKEDIN_MODAL_WAIT_MAX = 6

# Composer: steady keyboard typing (no per-char randomness)
LINKEDIN_KEY_DELAY_MS = 35
LINKEDIN_COMPOSER_READY_SECONDS = 2.0
LINKEDIN_AFTER_TYPE_SECONDS = 1.2
LINKEDIN_CONNECT_KEY_DELAY_MS = 30
# Thread vision skip window: OUTREACH_FOLLOWUP_DAYS in config/settings.py (default 7)

# OpenAI (linkedin.py) — keys in variables.env; one chosen at random per API call
def _collect_openai_keys() -> list[str]:
    keys: list[str] = []
    for name in (
        "OPENAI_API_KEY",
        "OPENAI_API_KEY_2",
        "OPENAI_API_KEY_3",
        "OPENAI_API_KEY_4",
        "OPENAI_API_KEY_5",
    ):
        k = _env(name)
        if k and k not in keys:
            keys.append(k)
    bulk = _env("OPENAI_API_KEYS")
    if bulk:
        for part in bulk.replace("\n", ",").split(","):
            part = part.strip().strip('"').strip("'")
            if part and part not in keys:
                keys.append(part)
    return keys


OPENAI_API_KEYS: list[str] = _collect_openai_keys()
OPENAI_API_KEY = OPENAI_API_KEYS[0] if OPENAI_API_KEYS else ""
OPENAI_MODEL = _env("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_VISION_MODEL = _env("OPENAI_VISION_MODEL", "gpt-4o-mini")


def pick_openai_api_key() -> str:
    if not OPENAI_API_KEYS:
        return ""
    return random.choice(OPENAI_API_KEYS)


def _linkedin_outreach_search_url() -> str:
    """Prefer variables.env; fall back to config/settings.py."""
    url = _env("LINKEDIN_OUTREACH_SEARCH_URL")
    if url:
        return url
    from config import settings

    return (getattr(settings, "LINKEDIN_OUTREACH_SEARCH_URL", None) or "").strip()


# LinkedIn people search URL (linkedin_screenshot_outreach.py / linkedin_dom_outreach.py)
LINKEDIN_OUTREACH_SEARCH_URL = _linkedin_outreach_search_url()


def _linkedin_outreach_start_page() -> int:
    raw = _env("LINKEDIN_OUTREACH_START_PAGE")
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    from config import settings

    return max(1, int(getattr(settings, "LINKEDIN_OUTREACH_START_PAGE", 1)))


LINKEDIN_OUTREACH_START_PAGE = _linkedin_outreach_start_page()


def _linkedin_outreach_skip_names() -> list[str] | None:
    raw = _env("LINKEDIN_OUTREACH_SKIP_NAMES")
    if raw:
        return [x.strip().lower() for x in raw.split(",") if x.strip()]
    return None


LINKEDIN_OUTREACH_SKIP_NAMES = _linkedin_outreach_skip_names()


def _linkedin_outreach_recruiters_only() -> bool | None:
    raw = _env("LINKEDIN_OUTREACH_RECRUITERS_ONLY")
    if raw is None:
        return None
    return raw.strip().lower() in ("1", "true", "yes", "on")


LINKEDIN_OUTREACH_RECRUITERS_ONLY = _linkedin_outreach_recruiters_only()

# Files

DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
LOGS_EMAIL_DIR = LOGS_DIR / "email"
LOGS_COMPANIES_DIR = LOGS_DIR / "companies"
LOGS_LINKEDIN_DIR = LOGS_DIR / "linkedin"


def company_log_dir(company_slug: str) -> Path:
    """Per-company folder, e.g. logs/companies/Microsoft/."""
    return LOGS_COMPANIES_DIR / company_slug


def recruiter_outreach_csv(company_slug: str) -> Path:
    """Per-company outreach log, e.g. logs/companies/Microsoft/recruiter_outreach.csv."""
    return company_log_dir(company_slug) / "recruiter_outreach.csv"


JOBS_CSV = DATA_DIR / "job_applications.csv"

PENDING_LOG = LOGS_EMAIL_DIR / "pending.log"
SENT_LOG = LOGS_EMAIL_DIR / "sent.log"
SUMMARY_LOG = LOGS_EMAIL_DIR / "summary.log"

# Pacing (anti-spam)

SEND_DELAY_MIN_SECONDS = 20
SEND_DELAY_MAX_SECONDS = 40

BREAK_AFTER_EMAILS_MIN = 8
BREAK_AFTER_EMAILS_MAX = 20
BREAK_DURATION_MIN_SECONDS = 90
BREAK_DURATION_MAX_SECONDS = 180

FIELD_DELAY_MIN_SECONDS = 2.0
FIELD_DELAY_MAX_SECONDS = 5.0
BEFORE_BODY_DELAY_MIN_SECONDS = 3.0
BEFORE_BODY_DELAY_MAX_SECONDS = 8.0
BEFORE_SEND_DELAY_MIN_SECONDS = 5.0
BEFORE_SEND_DELAY_MAX_SECONDS = 12.0

INBOX_SCROLL_PROBABILITY = 0.3

