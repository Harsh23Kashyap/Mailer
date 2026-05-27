"""
Non-technical user settings (edit this file).

Most users only change:
- email templates (below)
- auto-continue behavior after login (below)

Everything else (credentials/env, file paths, pacing) lives in `user/constant_p2.py`.
"""

from __future__ import annotations

# SPEED FACTOR (scale all waits/delays)
# Multiplier for every sleep/delay in the mail process.
# 1 = normal speed. 0.2 = 5x faster. 2 = 2x slower. 10 = very slow (anti-ban).
SLOW_FACTOR = 0.5

# LOGIN UX
AUTOMATIC_CONTINUE = True
VERIFICATION_WAIT_SECONDS = 20  # Timer (seconds) before auto-continuing after 2FA/verification

# LINKEDIN CONNECTIONS (for --linkedin-connections)
# Lists pair by index: position[i] + company[i] + pages[i].

LINKEDIN_POSITION = [
    "Recruiter",
    "Talent",
]
LINKEDIN_COMPANY = [
    "Palantir Technologies",
    "Palantir",
]
LINKEDIN_PAGES = [
    1,
    1,
]


LINKEDIN_SEARCH_WAIT_SECONDS = 10  # Wait time (seconds) after opening search results before proceeding
# Optional: custom note for connection requests. If empty, clicks "Send without a note".
LINKEDIN_CONNECTION_NOTE = ""

# LINKEDIN JOB SEARCH (for job searches)
# List of job keywords/roles to search for on LinkedIn

LINKEDIN_JOB_KEYWORDS = [
    "Forward Deployed Software Engineer",
    "Forward Deployed Engineer",
    "Software Engineer",
]

# EMAIL TEMPLATES (edit these!)
#
# University / professor outreach (this branch).
#
# Available placeholders you can use in subject/body:
# - {professor_greeting}  e.g. "Professor Shasha" (from name in jobs.csv)
# - {first_name}          first token of name (after Prof./Dr. prefix if present)
# - {last_name}
# - {company}             university name (e.g. "New York University")
# - {role}                role name only (default in CSV: "Research Internship")
# - {role_display}        role with optional job_id appended
# - {research_area}       optional focus area; set via job_id column (e.g. "wireless ML", "RAG systems")
# - {f_research_area_line}  auto-filled sentence when research_area/job_id is set; empty otherwise
# - {resume_link}
# - {job_id} / {job_ids}  same as research_area when you store a topic in job_id
#
# Body formatting (applied when sending via Gmail UI):
# - **bold**   _italic_   __underline__   __**bold + underline**__
#
# jobs.csv notes:
# - name: "Dennis Shasha" or "Professor Dennis Shasha"
# - company: university name
# - role: Research Internship (or MS/PhD research role title)
# - job_id: research focus for personalization (AI/ML, DS, or General Research for non-ML CS faculty)
# - multiple emails per row: comma or semicolon separated guesses
#
MULTI_EMAIL_STRATEGY = "cc_remaining"  # "first_success" | "cc_remaining"
# Repeat policy:
# True  -> send all rows currently present in jobs.csv
# False -> before send, remove previously-contacted people (by name/email) for companies that already have logs/<company>/ folder.
REPEAT_ALLOWED = True

# Edit signature below
_CANDIDATE_SIGNATURE = """Harsh Kashyap
Software Engineer at Apple · Research at NYU & Washington State University
harsh.kashyap2001@gmail.com · https://www.linkedin.com/in/harsh-kashyap"""

# Shared experience bullets (**bold**, _italic_, __underline__; see send_email formatting)
_EXPERIENCE_BULLETS = """
__**Where I've worked:**__

- __**NYU**__ (_Professor Dennis Shasha_): __**CustomNerd**__, a modular domain LLM framework with multi-domain corpora; manuscript in progress for _MDPI_.
- __**Washington State University**__ (_Dr. Parteek Kumar_): Dual-agent __**semantic job matching**__, using SentenceTransformers, Chroma/Qdrant, FastAPI, and a React UI for explainable match scores.
- __**Apple**__ (_Software Engineer II; former intern_): macOS engineering tool adopted by __**600+ engineers**__; __**RAG/FAISS**__ incident triage; __**multi-agent**__ LTE Layer 2 codegen (_~100K+ lines_ of spec-grounded C/C++); React tooling and __**XGBoost**__ SLA prediction during my internship.
- __**Cisco**__ (_undergraduate intern_): Full-stack and __**data/analytics**__ work on production engineering systems and internal tooling.
"""

JOB_TEMPLATES: list[dict[str, str]] = [
    {
        "subject": "SWE at Apple | Interested in Research internship at {company}",
        "body": """Dear {professor_greeting},

I hope you're doing well. I reached out around this time last year and wanted to try again, and I'm still very interested in finding a way to work with your group at {company}.

My name is Harsh Kashyap. I'm reaching out to ask whether you might have room for a {role} in your group at {company} this summer or fall.
""" + _EXPERIENCE_BULLETS + """
I genuinely enjoy research work and I'm comfortable owning a project end to end. I think I'd be a good fit for your lab because I can both run experiments and build something others can actually use.
I'm not seeking funding, and would be happy to contribute on a volunteer basis if that's easier for your group.

{f_research_area_line}If you're taking interns or research assistants, I'd love a short conversation about whether my background could be useful to your group.

Resume: {resume_link}

Thanks so much for reading,
""" + _CANDIDATE_SIGNATURE,
    },
    {
        "subject": "SWE at Apple | Interested in a {role} under your guidance ({company})",
        "body": """Dear {professor_greeting},

I'm Harsh Kashyap. I messaged you around this time last year and am reaching out again, and I wanted to see if there might be a way to work with your group at {company}.

I'm currently at Apple as a software engineer, and I'm hoping to join your group as a {role} at {company}. Your work seems closely aligned with what I like doing: _applied ML_, retrieval systems, and building tools people rely on day to day.
""" + _EXPERIENCE_BULLETS + """
The through-line across these roles is the same: take a fuzzy problem, prototype fast, then harden it until it works for real users.

I'm not seeking funding, and would be happy to contribute on a volunteer basis if that's easier for your group.
{f_research_area_line}Would you be open to a short call? I'd appreciate hearing what your lab is focused on right now and whether you might have an opening for a research intern.

Resume: {resume_link}

Warm regards,
""" + _CANDIDATE_SIGNATURE,
    },
    {
        "subject": "SWE at Apple | Inquiry regarding a {role} position under your guidance at {company}",
   
        "body": """Dear {professor_greeting},

Hope this email finds you well. I'm Harsh, a SWE II at Apple (ex-PayPal). I reached out about this time last year and am trying again, and I'm interested in a {role} with your group at {company}.

I wanted to reach out directly because your research direction looks like a strong fit. I've already worked with professors at NYU and Washington State University, and I'm looking for that same kind of hands-on research environment again.

__**Quick snapshot of my background:**__

- __**NYU**__ (_Professor Dennis Shasha_): __**CustomNerd**__, modular domain LLM stacks and multi-domain corpora; paper in progress for _MDPI_.
- __**Washington State University**__ (_Dr. Parteek Kumar_): Dual-agent __**semantic matching**__, SentenceTransformers, Chroma/Qdrant, FastAPI, React UI for explainable scores.
- __**Apple**__ (_SWE II; former intern_): Swift/SwiftUI tools for __**600+ engineers**__; __**RAG/FAISS**__ triage; __**multi-agent**__ telecom codegen (~100K+ lines C/C++); React + **XGBoost SLA prediction.
- __**Cisco**__ (_undergraduate intern_): Full-stack and __**data/analytics**__ on production engineering systems.

I'd like to contribute somewhere the work is substantive, and I think I'd be a strong addition to a team that wants someone who can code, experiment, and follow through.
I'm not seeking funding, and would be happy to contribute on a volunteer basis if that's easier for your group.

{f_research_area_line}Happy to share more detail or code samples if that's helpful. Resume: {resume_link}

Thank you,
""" + _CANDIDATE_SIGNATURE,
    },
]
