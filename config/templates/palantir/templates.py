"""Email job templates. Placeholders: {first_name}, {company}, {role}, {resume_link}, {job_id}."""
from __future__ import annotations

from config.templates.signature import CANDIDATE_SIGNATURE

# Palantir FDE (Forward Deployed Software Engineer).
JOB_TEMPLATES_PALANTIR: list[dict[str, str]] = [
    {
        "subject": "Apple SWE II (3+ yrs) | {role} at {company}",
        "body": """Dear {first_name},

I'm **Harsh Kashyap**, **Software Engineer II at Apple** (ex **PayPal**, **Cisco**), reaching out about **{role}** at **{company}**. I applied on the careers portal and wanted to share a bit more context on my background.

I have **3+ years** shipping production software and my work lines up closely with **Forward Deployed Engineering**: sit with domain experts, turn ambiguous requirements into systems people run every day, and stay through production hardening.

**Applied AI and systems (Apple)**

• Led a **multi-agent AI system** (__56 agents, 5 domain experts__) for greenfield LTE development: **100K+ lines of C/C++** generated and validated in production workflows; cut the cycle from **~3.5 years to ~6 months** with **simulation-driven feedback loops**
• Built an **LLM triage platform** (**RAG + FAISS**, Jenkins CI/CD) handling **700+ incidents/month** across **8 teams**
• Shipped a **macOS platform (Swift/SwiftUI)** used by **600+ engineers**, saving **~$720K/year** on one product
• Owned cellular **lab bring-up and automation**; reduced setup from **~3 weeks to under 2 days**

**Full-stack and backend (PayPal, Apple)**

• **Python**, **TypeScript/React**, **Node.js**, APIs, observability, and CI for services other teams depend on
• **Full-stack SLA monitoring** (React + backend + Slack integration) that cut triage time by **~40%** across systems
• Comfortable with technical discovery, architecture through launch, and working with non-engineer stakeholders

I'm based in **Bangalore** and open to relocation and travel. I'd welcome a conversation about the **FDE** role at **{company}**.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Apple SWE II | {role} at {company}",
        "body": """Dear {first_name},

I applied for **{role}** at **{company}** and wanted to follow up with a direct summary of my profile.

**Harsh Kashyap** · **SWE II at Apple** · **3+ years** · ex **PayPal** and **Cisco**

Palantir's FDE work is what I already do: embed with the people who own the problem, ship under real constraints, and iterate from production feedback. A few highlights from my resume:

**Production AI and data**

• **Multi-agent orchestration** at scale with domain-expert validation loops
• **RAG pipelines** (**FAISS**, hybrid retrieval) on operational and telemetry data
• **3GPP-aware** hybrid retrieval and codegen workflows for LTE Layer 2 components (RLC, PDCP, MAC)

**Platforms and impact**

• Internal tools adopted by **600+ engineers** with measurable cost savings (**~$720K/year** on one macOS product)
• Incident and triage systems at **700+ issues/month** across **8 cross-functional teams**
• Greenfield LTE initiative: **100K+ LOC** delivered; **~3.5 year to ~6 month** compression on a major development cycle

**Engineering stack**

• **Python**, **C/C++**, **Swift/SwiftUI**, **TypeScript**, **React**, **Node.js**
• Backend services, APIs, CI/CD, Docker, Jenkins, on-call and ops at scale

I applied on the careers portal. Resume below if useful.

**Resume:** {resume_link}

Best,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "SWE II at Apple | {role} at {company}",
        "body": """Dear {first_name},

Quick introduction regarding **{role}** at **{company}**.

I'm a **Software Engineer II at Apple** with **3+ years** of experience across **Apple**, **PayPal**, and **Cisco**. I'm targeting **Forward Deployed Software Engineer** roles because I want customer-facing, end-to-end ownership: discovery, build, deploy, and improve in production.

**Why I'm a strong fit for FDE**

• **End-to-end delivery:** from ambiguous specs with domain engineers to shipped software used daily by large engineering orgs
• **Applied AI in production:** multi-agent systems (**56 agents**), **RAG + FAISS**, evaluation and simulation feedback loops, not notebook prototypes
• **Scale and adoption:** platforms serving **600+ engineers**, **700+ operational issues/month**, **8 teams**
• **Full-stack depth:** **Python** backends, **React/Node** (PayPal), **Swift/SwiftUI** (Apple), APIs, observability, CI
• **Infra ownership:** led lab bring-up and workflow automation with **>10x** setup speedup

Outside Apple I have shipped production **React/Node.js** at **PayPal** and worked on GenAI research at **NYU** (CustomNerd, under review). I'm based in **Bangalore**, open to relocation and travel per the role.

I applied on the careers portal. Sharing my background here for easy reference.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
]
