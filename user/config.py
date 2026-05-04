"""
Non-technical user settings (edit this file).

Most users only change:
- email templates (below)
- auto-continue behavior after login (below)

Everything else (credentials/env, file paths, pacing) lives in `user/constant_p2.py`.
"""

from __future__ import annotations

# Multiplier for mail-process delays.
# 1 = normal, 0.2 = faster, 2 = slower.
SLOW_FACTOR = 1

AUTOMATIC_CONTINUE = True
VERIFICATION_WAIT_SECONDS = 20  # Seconds before auto-continue after verification.

# Mail-only mode on this branch: LinkedIn inputs intentionally disabled.
LINKEDIN_POSITION: list[str] = []
LINKEDIN_COMPANY: list[str] = []
LINKEDIN_PAGES: list[int] = []
LINKEDIN_SEARCH_WAIT_SECONDS = 10
LINKEDIN_CONNECTION_NOTE = ""
LINKEDIN_JOB_KEYWORDS: list[str] = []

# Placeholders for subject/body:
# - {first_name}
# - {company}
# - {role}         role name only
# - {role_display} role with job id(s) when available
# - {resume_link}
# - {job_id}       best-effort single job id
# - {job_ids}      comma-separated job ids
#
# jobs.csv notes:
# - `job_id` may be empty/NULL/None
# - multiple job_ids: comma or semicolon separated
# - multiple emails per row: comma or semicolon separated
# - MULTI_EMAIL_STRATEGY:
#   "first_success" -> try each email until one send succeeds
#   "cc_remaining"  -> To=first email, CC=remaining emails
MULTI_EMAIL_STRATEGY = "cc_remaining"  # "first_success" | "cc_remaining"
# Repeat policy:
# True  -> send all current rows in jobs.csv
# False -> skip previously-contacted people for companies with existing logs/<company>/
REPEAT_ALLOWED = True

_CANDIDATE_SIGNATURE = """Taranum Wasu
Hyderabad, India
taranumwasu121@gmail.com
https://www.linkedin.com/in/taranum-wasu"""

JOB_TEMPLATES: list[dict[str, str]] = [
    {
        "subject": "SDE at Amazon | {role} at {company}",
        "body": """Dear {first_name},

I'm a **Software Development Engineer at Amazon**, reaching out regarding the **{role}** role at **{company}**.

I work on production systems that combine **experimentation infrastructure**, **distributed data pipelines**, and **backend services**.

Recently, I helped build core components of an experimentation platform for geospatial analytics and enabled **3+ teams** to independently run experiments, reducing setup time by **85%**.

__Some additional work I have led:__

• Built AWS Glue + DynamoDB ingestion pipelines processing **100M+ rows** for low-latency analytics  
• Developed real-time monitoring with EventBridge, Lambda, and CloudWatch, reducing detection latency from **days to minutes**  
• Introduced validation systems that cut configuration errors by **90%** and user-reported issues by **45% QoQ**  

I enjoy **ownership-heavy engineering work** where **data, systems, and product impact** come together.

I've applied through the portal and would appreciate the opportunity to connect.

**Resume:** {resume_link}

Thanks,  
""" + _CANDIDATE_SIGNATURE
    },
    {
        "subject": "Amazon SDE | Interested in {role} at {company}",
        "body": """Dear {first_name},

I'm currently a **Software Development Engineer at Amazon**, and I came across the **{role}** role at **{company}**.

My focus has been on building **reliable backend and data systems** for **experimentation and analytics at scale**.

__Highlights from recent work:__

• Architected a self-service experimentation ecosystem used by multiple teams, reducing operational dependency and setup effort by **85%**  
• Built **Treatment Effect Analysis** services and interfaces for configurable experiment evaluation  
• Resolved a **region-wide EU data inconsistency** issue and enabled safe historical backfills across production pipelines  

Before Amazon, at **Barclays**, I built reporting and automation systems that improved pipeline reliability and reduced report turnaround time.

I’m particularly interested in **{company}** because of the scope for **high-impact engineering ownership**.

Would love to connect if this aligns.

**Resume:** {resume_link}

Thanks,  
""" + _CANDIDATE_SIGNATURE
    },
    {
        "subject": "SDE | {role} at {company}",
        "body": """Dear {first_name},

I'm a **Software Development Engineer at Amazon**, reaching out regarding the **{role}** role at **{company}**.

My recent work focuses on building **production-grade backend services and distributed data systems** for experimentation-driven products.

__At Amazon, I have worked on:__

• **Core platform components** for geospatial experimentation workflows  
• **ETL and ingestion pipelines** using AWS services for large-scale analytical datasets  
• **Monitoring and integrity guardrails** to prevent silent failures and protect data correctness  

I previously worked at **Barclays** on reporting automation and production support systems for internal clients.

I’m interested in **{company}** because of the focus on **end-to-end engineering ownership** and **measurable business impact**.

I’ve applied through the portal and would appreciate the opportunity to connect.

**Resume:** {resume_link}

Best,  
""" + _CANDIDATE_SIGNATURE
    },

]
