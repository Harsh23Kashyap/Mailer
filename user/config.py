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
SLOW_FACTOR = 1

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
    "Etsy",
    "MarvelX AI",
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
    "Software Engineer Data",
    "Software Engineer Backend"
]

# EMAIL TEMPLATES (edit these!)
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
REPEAT_ALLOWED = True

# Edit signature below: replace Your Name, your.email@example.com, +1-xxx, and LinkedIn URL
_CANDIDATE_SIGNATURE = """Harsh Kashyap
Bangalore, India 
harsh.kashyap2001@gmail.com
https://www.linkedin.com/in/harsh-kashyap"""

JOB_TEMPLATES: list[dict[str, str]] = [
    {
        "subject": "Currently SWE II at Apple (ex-PayPal, Cisco) | Interested in {role} role at {company}",
        "body": """Dear {first_name},

I'm a **Software Engineer II at Apple** with 3+ years of experience, and I'm reaching out about the {role} role at {company}.

I work on GenAI and full-stack systems at Apple, mostly internal tooling used by engineering teams. A few examples:

• macOS Development - A __Swift/SwiftUI__ macOS app that replaced a fragile 5G testing workflow for 600+ engineers and saved **~$720K/year**.
• GenAI - An **MCP** _(Model Context Protocol)_ and **LLM triage system** (RAG + FAISS + Jenkins) that now handles **700+ incidents/month** across 8 teams, and I coordinated a team of 5 domain engineers and 56 agents to build a greenfield LTE base station project from scratch, **reducing POC development time from 3 years to under 3.5 months**.
• FullStack - Built a **full-stack SLA monitoring platform** (_React + backend services + Slack bot_) that unified incident signals across systems, cut triage time by **~40%**, and triggered proactive alerts to prevent SLA breaches.

I've also done GenAI research at **New York University** _(Prof. Dennis Shasha, CustomNerd, under review)_ and shipped React/Node.js at **PayPal**.

I've applied through the portal as well. I know this isn't the standard channel, so I appreciate you taking the time to read this.

Given my recent impact in GenAI, full-stack, and app development, I believe I can quickly contribute to {company} teams building practical and scalable AI-driven products.

**Resume:** {resume_link}

Thanks,
""" + _CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Software Engineer II at Apple (ex-PayPal, Cisco) | Interested in {role} role at {company}",
   
        "body": """Dear {first_name},

I'm a **Software Engineer II at Apple** with 3+ years of experience, reaching out regarding the {role} role at {company}.

A few things I've shipped:

• macOS Development - A __Swift/SwiftUI__ macOS app that replaced a clunky 5G testing setup for 600+ engineers. It became the default tool across the org and saves **~$720K/year**.
• GenAI - An **LLM triage system** (RAG + FAISS + Jenkins CI/CD) handling **700+ incidents/month** for 60+ engineers across 8 teams, automating what used to be a manual triage loop, and I coordinated a team of 5 domain engineers and 56 agents to build a greenfield LTE base station project from scratch, **reducing POC development time from 3 years to under 3.5 months**.
• FullStack - Delivered a **full-stack SLA monitoring platform** (_React + backend services + Slack bot_) that consolidated multi-system incident data, reduced triage time by **~40%**, and helped teams prevent SLA breaches with proactive alerting.

Outside of Apple: GenAI research at **New York University** _(Prof. Dennis Shasha, CustomNerd, under MDPI review)_ and React/Node.js at **PayPal**.

I've applied through the portal, and I also wanted to reach out directly. Thanks for taking a moment to read this.

I'm interested in {company} because the work combines engineering depth with customer impact, including AI and full-stack product development, which is where I do my best work.

**Resume:** {resume_link}

Thanks,
""" + _CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "SWE II at Apple (ex-PayPal) | Interested in {role} role at {company}",
        "body": """Dear {first_name},

I'm a **Software Engineer II at Apple** with 3+ years of experience, previously at **PayPal**, and I'm interested in the {role} role at {company}.

My recent work at Apple spans GenAI and full-stack systems:

• macOS Development - A __Swift/SwiftUI__ macOS app that overhauled a 5G testing workflow for 600+ engineers, saving **~$720K/year**.
• GenAI - An **MCP** _(Model Context Protocol)_ and **LLM triage system** (RAG + FAISS + Jenkins) built for 8 teams, handling **700+ incidents/month**, and I coordinated a team of 5 domain engineers and 56 agents to build a greenfield LTE base station project from scratch, **reducing POC development time from 3 years to under 3.5 months**.
• FullStack - Shipped a **full-stack SLA monitoring platform** (_React + backend services + Slack bot_) that brought multi-system incident data into one workflow, lowered triage time by **~40%**, and proactively alerted teams before SLA breaches.

I've also done GenAI research at **New York University** _(Prof. Dennis Shasha, CustomNerd, under MDPI review)_ and built production React/Node.js at **PayPal**.

I've applied through the portal as well. Thank you for your time and consideration.

I see a strong fit with {company}, and I can bring hands-on GenAI, full-stack, and application delivery experience from research through production rollout.

**Resume:** {resume_link}

Thanks for your time,
""" + _CANDIDATE_SIGNATURE + """
""",
    },
]
