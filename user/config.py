"""
Non-technical user settings (edit this file).

Most users only change:
- email templates (below)
- auto-continue behavior after login (below)

Everything else (credentials/env, file paths, pacing) lives in `user/constant_p2.py`.
"""

from __future__ import annotations

# ======================
# SPEED FACTOR (scale all waits/delays)
# ======================
# Multiplier for every sleep/delay in the mail process.
# 1 = normal speed. 0.2 = 5x faster. 2 = 2x slower. 10 = very slow (anti-ban).
SLOW_FACTOR = 1

# ======================
# LOGIN UX
# ======================
AUTOMATIC_CONTINUE = True
VERIFICATION_WAIT_SECONDS = 20  # Timer (seconds) before auto-continuing after 2FA/verification

# ======================
# LINKEDIN CONNECTIONS (for --linkedin-connections)
# ======================
# Lists pair by index: position[i] + company[i] + pages[i].

LINKEDIN_POSITION = [
    "Manager",
    "Talent",
    "HR",
    "Software Engineer",
    "all"
]
LINKEDIN_COMPANY = [
    "Mistral AI",
    "Mistral AI",
    "Mistral AI",
    "Mistral AI",
    "Mistral AI"
]
LINKEDIN_PAGES = [
    1,
    1,
    1,
    1,
    1
]

LINKEDIN_SEARCH_WAIT_SECONDS = 10  # Wait time (seconds) after opening search results before proceeding
# Optional: custom note for connection requests. If empty, clicks "Send without a note".
LINKEDIN_CONNECTION_NOTE = ""

# ======================
# LINKEDIN JOB SEARCH (for job searches)
# ======================
# List of job keywords/roles to search for on LinkedIn

LINKEDIN_JOB_KEYWORDS = [
    "Software Engineer Data",
    "Software Engineer Backend"
]

# ======================
# EMAIL TEMPLATES (edit these!)
# ======================
#
# Available placeholders you can use in subject/body:
# - {first_name}
# - {company}
# - {role}            (role name only, no job IDs — use in subject for clean lines)
# - {role_display}    (role with job id(s) appended when available — use in body)
# - {resume_link}
# - {job_id}          (best-effort single job id string; blank if not available)
# - {job_ids}         (comma-separated job ids; blank if not available)
#
# jobs.csv notes:
# - `job_id` can be empty/NULL/None
# - multiple job_ids supported via comma or semicolon separators (e.g. "123,456" or "123;456")
# - multiple emails per row: use comma or semicolon to list guesses (e.g. "john.smith@x.com,j.smith@x.com,johnsmith@x.com").
#   MULTI_EMAIL_STRATEGY: "first_success" = try each in order until one sends. "cc_remaining" = To=first, CC=rest (one send).
MULTI_EMAIL_STRATEGY = "cc_remaining"  # "first_success" | "cc_remaining"
# Repeat policy:
# True  -> send all rows currently present in jobs.csv
# False -> before send, remove previously-contacted people (by name/email) for companies that already have logs/<company>/ folder.
REPEAT_ALLOWED = False

# Edit signature below: replace Your Name, your.email@example.com, +1-xxx, and LinkedIn URL
_CANDIDATE_SIGNATURE = """Harsh Kashyap
Bangalore, India 
harsh.kashyap2001@gmail.com
https://www.linkedin.com/in/harsh-kashyap"""

JOB_TEMPLATES: list[dict[str, str]] = [
    {
        "subject": "Application for Software Engineer at {company} : Currently SWE 2 at Apple",
        "body": """Dear {first_name},

I am excited to apply for the **{role}** position at **{company}**. I am a Software Engineer II at Apple with prior experience at PayPal.

__**Experience:**__

• **Apple** — Built __Swift__ / __SwiftUI__ desktop apps for 5G protocol testing and an in-house XML/ASN.1 editor, achieving 80% migration from terminal to GUI. Architected a GenAI/ML triage pipeline using __LLM agents__, __RAG__, and __embeddings__—automating 1,050+ tickets for 60+ engineers (~85% reduction in manual triage). Supervised interns on an AI Workspace Optimizer (__RAG__, Pinecone), cutting manual effort by 73%. Led cellular lab bring-up in India.
• **PayPal** — Drove 13% audit efficiency gain for Global Merchant Lending using __React__, Node.js, and internal frameworks; automated manual workflows and ensured CECL compliance.
• **Internships** — **Apple** (SPA with __OracleJet__, __HTML__, ML for SLA prediction), **Tata 1mg** (__Celery__/RabbitMQ), **Cisco** (Python, SDWAN dashboards), **Licious** (__Swift__ to __Flutter__ migration, 5K+ LOC refactor), **YASH Technologies** (__Java__, Spring Boot): end-to-end ownership across full-stack, data, and mobile.
• **Research** — NYU & WSU: __AI/ML__ systems including CustomNerd (domain-specific expert frameworks with __RAG__), agentic job matching on AWS (EventBridge, OpenSearch, __embeddings__, SageMaker Clarify); authored a paper and co-authored another in MDPI.

**Job ID:** {role_display}

**Resume:** {resume_link}

Thank you for considering my application. I would be glad to discuss how my experience can contribute to {company}.


P.S. I know the careers portal. I just wanted to reach out because I really believe in {company} and want to connect with like minds; I know applications can get lost in the system. I thought I'd reach out directly.

Sincerely,
""" + _CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Application for Software Engineer at {company} : Currently SWE 2 at Apple",
        "body": """Hello {first_name},

I'm reaching out to express my interest in the **{role}** opportunity at **{company}**. I'm a Software Engineer II at Apple with prior experience at PayPal.

__**Highlights:**__

• **Apple** — __Swift__ / __SwiftUI__ apps for 5G testing and XML tooling; GenAI/ML pipeline with __LLM agents__ and __RAG__ for triage (60+ engineers, ~85% manual reduction); AI Workspace Optimizer (73% effort cut). 80% terminal-to-GUI migration.
• **PayPal** — __React__, Node.js; 13% audit efficiency for Merchant Lending; CECL compliance.
• **Internships** — **Apple** (__OracleJet__, __HTML__, ML/XGBoost), **Tata 1mg** (Celery/RabbitMQ), **Cisco** (Python, dashboards), **Licious** (__Flutter__ migration), **YASH Technologies** (__Java__, Spring Boot): full-stack and data experience across 5 companies.
• **Research** — NYU & WSU: __AI/ML__ frameworks (CustomNerd, agentic matching); authored and co-authored a paper in MDPI; __RAG__, __embeddings__, SageMaker; deployed on AWS.

**Role ID:** {role_display}

**Resume:** {resume_link}

I'd be happy to discuss how my experience can contribute to {company}'s engineering goals.

P.S. I know the careers portal. I just wanted to reach out because I really believe in {company} and want to connect with like minds; I know applications can get lost in the system. I thought I'd reach out directly.

Best regards,
""" + _CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Application for Software Engineer at {company} : Currently SWE 2 at Apple",
        "body": """Dear {first_name},

I am writing to express my enthusiasm for the **{role}** role at **{company}**. I am a Software Engineer II at Apple with prior experience at PayPal.

__**Profile:**__

• **Apple** — __Swift__, __SwiftUI__ for 5G protocol testing and XML editor; GenAI/ML triage with __LLM agents__, __RAG__, __embeddings__ (1,050+ tickets, 60+ engineers); AI Workspace Optimizer (73% reduction); 80% terminal-to-GUI migration. Led cellular lab bring-up in India.
• **PayPal** — __React__, Node.js; 13% audit efficiency for Global Merchant Lending; CECL.
• **Internships** — **Apple** (__OracleJet__, __HTML__, ML pipeline), **Tata 1mg** (Celery/RabbitMQ), **Cisco** (SDWAN, Python), **Licious** (__Flutter__ migration, 5K LOC), **YASH Technologies** (__Java__, Spring Boot): broad exposure to __Flutter__, __Java__, __HTML__, and backend systems.
• **Research & Publications** — __AI/ML__ at NYU & WSU: authored a paper in MDPI and co-authored another; CustomNerd domain experts, agentic job matching, __RAG__, __embeddings__, SageMaker; AWS deployment.

**Role ID:** {role_display}
**Resume:** {resume_link}

Thank you for your time. I look forward to the possibility of contributing to {company}.

P.S. I know the careers portal. I just wanted to reach out because I really believe in {company} and want to connect with like minds; I know applications can get lost in the system. I thought I'd reach out directly.

Sincerely,
""" + _CANDIDATE_SIGNATURE + """
""",
    },
]
