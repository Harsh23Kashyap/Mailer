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
SLOW_FACTOR = 0.2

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
#
# Palantir: when `jobs.csv` company contains "palantir", `send_email` uses JOB_TEMPLATES_PALANTIR (same placeholders).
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
    "subject": "SWE II at Apple | {role} at {company}",

    "body": """Dear {first_name},

I'm a **Software Engineer II at Apple**, reaching out regarding the {role} role at {company}.

My work focuses on solving **ambiguous, high-impact engineering problems** and turning them into production systems.

Recently, I **led a greenfield initiative** to accelerate LTE base station development by building a **multi-agent AI system** (__56 agents, 5 domain experts__) that generated and validated **100K+ lines of C/C++ code**, reducing development cycles from **~3.5 years to ~6 months** using **simulation-driven feedback loops**.

Beyond that:

• **macOS Platform** - Built a *Swift/SwiftUI* tool used by **600+ engineers**, saving **~$720K/year**  
• **Incident System** - Designed a system handling **700+ issues/month** across **8 teams**, reducing manual debugging effort  
• **Infra Ownership** - Led cellular lab bring-up, reducing setup time from *3 weeks* to *<2 days*  

I enjoy working on problems where the solution isn’t obvious upfront and requires combining **systems + data + domain understanding**.

The way {company} approaches real-world, end-to-end problem solving really aligns with my preferred way of working.

I've applied through the portal and would appreciate the chance to connect.

**Resume:** {resume_link}

Thanks,  
""" + _CANDIDATE_SIGNATURE
},
    {
    "subject": "Apple SWE II | Interested in {role} at {company}",

    "body": """Dear {first_name},

I'm currently a **Software Engineer II at Apple**, and I came across the {role} role at {company}.

Most of my work involves taking __unclear, messy problems__ and building systems that teams can actually rely on.

One example - I built a **multi-agent AI system** (__56 agents + 5 domain experts__) to accelerate LTE base station development, generating **100K+ lines of C/C++** and reducing timelines from **multi-year (~3.5 years) to ~6 months**.

Other things I’ve worked on:

• A **macOS platform** used by **600+ engineers**, saving **~$720K/year**  
• A **production incident system** handling **700+ issues/month** across **8 teams**  
• End to end ownership of **cellular infra setup**, reducing setup time by >10x  

I’m particularly interested in {company} because of the emphasis on **ownership + real-world problem solving**, which is exactly the kind of work I enjoy.

Would love to connect if this aligns.

**Resume:** {resume_link}

Thanks,  
""" + _CANDIDATE_SIGNATURE
},
    {
    "subject": "SWE II at Apple | {role} at {company}",

    "body": """Dear {first_name},

I'm a **Software Engineer II at Apple**, reaching out regarding the {role} role at {company}.

My recent work sits at the intersection of **systems engineering and applied AI**, focused on building reliable, production-grade solutions.

I recently **architected a multi-agent AI system** to build LTE Layer 2 components (RLC, PDCP, MAC), using a **3GPP-aware hybrid retrieval pipeline** and simulation feedback loops to generate **100K+ lines of C/C++**, reducing development timelines from **~3.5 years to ~6 months**.

In addition:

• Built a **high-adoption macOS platform** (600+ engineers, **~$720K/year savings**)  
• Designed a **distributed incident triage system** (700+ issues/month, 8 teams)  
• Led **infra + lab automation**, improving setup speed by >10x  

I’m interested in {company} because of the focus on **deep technical problem solving in real world environments**, which aligns closely with my experience.

I’ve applied through the portal and would appreciate the opportunity to connect.

**Resume:** {resume_link}

Best,  
""" + _CANDIDATE_SIGNATURE
},

]
