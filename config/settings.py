"""Behavior settings: templates in config/templates/, secrets in config/environment.py."""

from __future__ import annotations

# SPEED FACTOR (scale all waits/delays)
# Multiplier for every sleep/delay in the mail process.
# 1 = normal speed. 0.2 = 5x faster. 2 = 2x slower. 10 = very slow (anti-ban).
SLOW_FACTOR = 1

# LOGIN UX
AUTOMATIC_CONTINUE = True
VERIFICATION_WAIT_SECONDS = 40  # Timer (seconds) before auto-continuing after a password / 2FA / OTP prompt
QUICK_VERIFICATION_WAIT_SECONDS = 10  # Shorter timer when no password field appeared (Touch ID / saved session)

# LINKEDIN CONNECTIONS (for --linkedin-connections)
# Lists pair by index: position[i] + company[i] + pages[i].

LINKEDIN_POSITION = [
    "Recruiter",
    "Talent",
]
LINKEDIN_COMPANY = [
    "Stripe",
    "Stripe",
]
LINKEDIN_PAGES = [
    1,
    1,
]


LINKEDIN_SEARCH_WAIT_SECONDS = 10  # Wait time (seconds) after opening search results before proceeding
# Optional: custom note for connection requests. If empty, clicks "Send without a note".
LINKEDIN_CONNECTION_NOTE = ""
# Playwright connect outreach (linkedin_connect_outreach.py): max note length
LINKEDIN_CONNECT_NOTE_MAX_LEN = 250
LINKEDIN_CONNECT_MAX_PER_SESSION = 20

# LINKEDIN RECRUITER OUTREACH (linkedin_dom_outreach.py, linkedin_screenshot_outreach.py)
# Search URL: set LINKEDIN_OUTREACH_SEARCH_URL in variables.env (recommended).
# Filters + templates: {company}, {role}, {first_name}, {resume_link}
# Override per run: --company Google --role "ML Engineer"  (--url only if needed)
LINKEDIN_OUTREACH_COMPANY = "Stripe"  # default target; any company via --company
LINKEDIN_OUTREACH_ROLE = "Recruiter"  # role you're targeting
# First names or substrings to never message (case-insensitive)
LINKEDIN_OUTREACH_SKIP_NAMES = ["noor", "harshit"]
# When True, skip search results whose headline does not look like recruiting/talent/HR
LINKEDIN_OUTREACH_RECRUITERS_ONLY = True
# Fallback if not in variables.env — copy your LinkedIn search bar URL into variables.env instead
LINKEDIN_OUTREACH_SEARCH_URL = (
    "https://www.linkedin.com/search/results/people/"
    "?keywords=Talent&origin=GLOBAL_SEARCH_HEADER&network=%5B%22S%22,%22O%22%5D"
    "&geoUrn=%5B%22102713980%22%5D&currentCompany=%5B%222135371%22%5D"
    "&page=1&spellCorrectionEnabled=true&prioritizeMessage=false"
)
LINKEDIN_OUTREACH_PAGES = 5
LINKEDIN_OUTREACH_START_PAGE = 1  # override in variables.env after finishing earlier pages
LINKEDIN_OUTREACH_MAX_PER_SESSION = 10
OUTREACH_FOLLOWUP_DAYS = 7
# Skip re-contact if linkedin_outreach_log.csv shows sent/skipped_recent within this window
OUTREACH_LOG_RECONTACT_DAYS = 7
OUTREACH_SCREENSHOT_BATCH_SIZE = 5
# Profile screenshot → ChatGPT before send (skip Open to Work; personalized DM)
OUTREACH_USE_PROFILE_VISION = True
OUTREACH_CANDIDATE_BRIEF = (
    "Harsh Kashyap, Software Engineer II at Apple (ex PayPal, Cisco). "
    "Targeting SWE and FDE (Forward Deployed Engineer) roles at the target company. "
    "Available to join by end of July 2026; quick to join / short notice OK. "
    "Backend, distributed systems, platform tooling, customer-facing technical work for FDE. "
    "Startup experience: Licious, Tata 1mg. "
    "macOS tool for 600+ engineers (~$720K/yr savings); "
    "incident system 700+ issues/month across 8 teams; "
    "multi-agent AI (56 agents, 100K+ lines C/C++, LTE cycle ~3.5y to ~6mo)."
)

RECRUITER_TITLE_KEYWORDS = [
    "talent recruiter",
    "technical recruiter",
    "technical recruiting",
    "engineering recruiter",
    "university recruiter",
    "recruiting partner",
    "talent acquisition",
    "human resources",
    "recruiter",
    "recruiting",
    "talent",
    "campus recruiting",
    "people operations",
    "staffing",
    "sourcer",
]

ENGINEERING_HIRING_KEYWORDS = [
    "software engineering",
    "azure",
    "cloud",
    "ai",
    "infrastructure",
    "backend",
    "platform",
    "developer tools",
    "india",
    "engineering",
]

# Ghosted 1st-connection re-engagement (linkedin_reengage.py) — inbox-only, reply-first
REENGAGE_MIN_DAYS = 7
REENGAGE_COOLDOWN_DAYS = 30
REENGAGE_MAX_PER_SESSION = 100
REENGAGE_DELAY_MIN_SECONDS = 20
REENGAGE_DELAY_MAX_SECONDS = 60
REENGAGE_USE_PROFILE_VISION = True
REENGAGE_INBOX_MAX_CONVERSATIONS = 500

REENGAGE_ENGINEERING_TITLE_KEYWORDS = [
    "software engineer",
    "senior software engineer",
    "staff engineer",
    "principal engineer",
    "distinguished engineer",
    "engineering manager",
    "senior engineering manager",
    "director of engineering",
    "director, engineering",
    "vp engineering",
    "vp of engineering",
    "head of engineering",
    "tech lead",
    "technical lead",
    "platform engineer",
    "infrastructure engineer",
    "backend engineer",
    "machine learning engineer",
]

REENGAGE_RECRUITER_TITLE_KEYWORDS = [
    "recruiter",
    "technical recruiter",
    "senior recruiter",
    "talent partner",
    "talent acquisition",
    "recruiting manager",
    "university recruiter",
    "campus recruiter",
    "sourcer",
    "staffing",
]

# Templates: config/templates/<company>/ and config/templates/linkedin.py
from config.templates import (
    CANDIDATE_SIGNATURE,
    JOB_TEMPLATES,
    JOB_TEMPLATES_ADOBE,
    JOB_TEMPLATES_DATABRICKS,
    JOB_TEMPLATES_GOOGLE,
    JOB_TEMPLATES_PALANTIR,
    JOB_TEMPLATES_STRIPE,
    OUTREACH_MSG_CONNECT,
    OUTREACH_MSG_FOLLOWUP_AFTER_ACCEPT,
    OUTREACH_MSG_FOLLOWUP_NOREPLY,
    OUTREACH_MSG_MAIN,
    OUTREACH_MSG_REPLY_APPLY_ONLINE,
    OUTREACH_MSG_REPLY_RESUME,
    OUTREACH_MSG_REPLY_ROLE_LINKS,
    OUTREACH_MSG_REPLY_WRONG_AREA,
)

# EMAIL (send_email.py)
# Placeholders: {first_name}, {company}, {role}, {role_display}, {resume_link}, {job_id}, {job_ids}
# Company-specific bodies: config/templates/google/, databricks/, stripe/, adobe/, default/
MULTI_EMAIL_STRATEGY = "cc_remaining"  # "first_success" | "cc_remaining"
# Repeat policy:
# True  -> send all rows in data/job_applications.csv
# False -> before send, remove prior contacts when logs/companies/<company>/ exists
REPEAT_ALLOWED = True

# LINKEDIN JOB SEARCH (for job searches)
LINKEDIN_JOB_KEYWORDS = [
    "Forward Deployed Software Engineer",
    "Forward Deployed Engineer",
    "Software Engineer",
]
