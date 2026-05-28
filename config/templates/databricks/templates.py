"""Email job templates. Placeholders: {first_name}, {company}, {role}, {resume_link}, {job_id}."""
from __future__ import annotations

from config.templates.signature import CANDIDATE_SIGNATURE

# Databricks — Lakeflow Connect / full stack.
JOB_TEMPLATES_DATABRICKS: list[dict[str, str]] = [
    {
        "subject": "Apple SWE II | Lakeflow Connect full stack (SDE 2) @ {company}",
        "body": """Dear {first_name},

I'm a **Software Engineer II at Apple**, reaching out about the **{role}** opening at **{company}** (posting **{job_id}**). I've applied on the careers site as well.

The Lakeflow Connect problem resonates with how I work: **make a complex pipeline feel simple in the UI**, ship **React/TypeScript** surfaces people actually use, and wire them cleanly to **backend APIs** so customers can configure, monitor, and trust ingestion.

A few things I've shipped that map to that:

• **macOS (Swift/SwiftUI):** Replaced a fragile workflow for **600+ engineers**, now default tooling, **~$720K/year** savings. Heavy focus on clarity, adoption, and iteration from real user feedback.
• **Full-stack operations platform:** **React** + backend services + Slack integration; unified incident signals, **~40%** faster triage, proactive alerts across systems.
• **PayPal:** Production **React/Node.js** on internal lending tooling.
• **Python / Java** for services and automation; comfortable in **AWS**-style delivery and CI (Docker, Jenkins).

I'd like to bring that mix (**frontend craft, API integration, and ownership of the full path to production**) to the Connect team.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Interested in Lakeflow Connect (SDE 2, frontend) | {company}",
        "body": """Dear {first_name},

I'm writing about the **{role}** role at **{company}** (posting **{job_id}**).

At Apple I'm an **SWE II** building tools that turn messy operational data into something teams can configure and run without hand-holding. Lakeflow Connect's goal is **point-and-click connectors** and a clear experience to **set up and monitor pipelines**. That's the same shape of work I care about.

Recent work:

• **Swift/SwiftUI macOS app:** **600+** daily users; drove adoption by simplifying a previously terminal-heavy flow.
• **Incident / triage stack:** **RAG + FAISS**, **700+ issues/month**, **8 teams**; backend pipelines plus interfaces engineers use every day.
• **Full-stack SLA platform:** React, services, observability hooks; cut triage time materially and prevented SLA slips.
• Earlier **React/Node** at **PayPal**; research at **NYU** (CustomNerd) on applied ML systems.

Happy to walk through how I'd approach Connect UI (reusable components, embedding in Notebooks/SQL/Dashboards) if you're the right contact for this req.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "SWE II @ Apple | {role} @ {company}",
        "body": """Dear {first_name},

Quick note: I'm **Harsh Kashyap**, **Software Engineer II at Apple** (ex-**PayPal**), and I'm targeting **{role}** at **{company}**.

Why Connect is a fit: I like building **customer-facing UI** where the hard part is explaining state (what's configured, what's running, what failed) without drowning people in detail. That's been my day job on **macOS (Swift/SwiftUI)** and on **React**-based internal platforms.

Highlights:

• **600+ engineers** on a macOS product I owned; **~$720K/year** impact.
• **Full-stack** delivery: **React**, backend APIs, **Python/Java**, **SQL** on operational datasets, **Docker/Jenkins**-style CI.
• Shipped systems used for **monitoring and incident workflows** at scale (**700+ issues/month**).

I've applied for posting **{job_id}** and wanted to reach out directly in case you support hiring for Lakeflow / Lakehouse ingestion.

**Resume:** {resume_link}

Best,
""" + CANDIDATE_SIGNATURE + """
""",
    },
]
