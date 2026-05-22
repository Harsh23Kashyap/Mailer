"""
Low-priority constants and wiring (most users never touch this).

Moved here so `user/config.py` stays small and friendly.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# ======================
# OPTIONAL: load variables.env
# ======================

USE_DOTENV = True

PROJECT_ROOT = Path(__file__).resolve().parents[1]  # Mailer/
REPO_ROOT = PROJECT_ROOT.parent  # Mailer2/

if USE_DOTENV:
    for _env_path in (REPO_ROOT / "variables.env", PROJECT_ROOT / "variables.env"):
        if _env_path.exists():
            load_dotenv(_env_path)
            break

# ======================
# REQUIRED: your Gmail credentials
# ======================
# Recommended: set these in `variables.env` (safer).

SENDER_EMAIL = (os.getenv("SENDER_EMAIL") or "").strip() or ""  # e.g. "your.email@gmail.com"
PASSWORD_EMAIL = (os.getenv("PASSWORD_EMAIL") or "").strip() or ""  # your Gmail password (UI login)
RESUME_LINK = (os.getenv("RESUME_LINK") or "").strip() or ""  # link shown in email body
# Optional: share link for Airbnb-tailored PDF (see variables.env). If empty, Airbnb rows use RESUME_LINK.
RESUME_LINK_AIRBNB = (os.getenv("RESUME_LINK_AIRBNB") or "").strip() or ""

# LinkedIn (for connection-request automation)
LINKEDIN_EMAIL = (os.getenv("LINKEDIN_EMAIL") or "").strip() or ""
LINKEDIN_PASSWORD = (os.getenv("LINKEDIN_PASSWORD") or "").strip() or ""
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

# ======================
# FILES (usually don't change)
# ======================

DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"

JOBS_CSV = DATA_DIR / "jobs.csv"

PENDING_LOG = LOGS_DIR / "pending.log"
SENT_LOG = LOGS_DIR / "sent.log"
SUMMARY_LOG = LOGS_DIR / "summary.log"

# ======================
# PACING (anti-spam)
# ======================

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

