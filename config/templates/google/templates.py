"""Email job templates. Placeholders: {first_name}, {company}, {role}, {resume_link}, {job_id}."""
from __future__ import annotations

from config.templates.signature import CANDIDATE_SIGNATURE

# Google — FDE Generative AI, Google Cloud.
JOB_TEMPLATES_GOOGLE: list[dict[str, str]] = [
    {
        "subject": "Apple SWE II | {role} at {company}",
        "body": """Dear {first_name},

I'm **Harsh Kashyap**, **Software Engineer II at Apple** (ex **PayPal**), reaching out about **{role}** (**{job_id}**, on-site). I've applied on Google Careers as well.

The FDE Gen AI posting maps closely to what I've shipped: **production AI on cloud-style infra**, **Python** services, and pipelines over **structured + unstructured data** with **vector search** and **RAG**.

At Apple I **led a multi-agent system** (__56 agents, 5 domain experts__) that took an LTE initiative from conception to **100K+ lines of C/C++** in production workflows, with **simulation-driven feedback** and a cycle cut from **~3.5 years to ~6 months**. I also built an **incident platform** (**RAG + FAISS**, **700+ issues/month**, **8 teams**) and internal tools used by **600+ engineers** (**~$720K/year** savings on one macOS product).

I'm comfortable leading **technical discovery**, owning architecture end to end, and tuning real systems (__latency, cost, tracing__) not just demos.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Apple SWE II | Interested in {role} at {company}",
        "body": """Dear {first_name},

I applied for **{role}** at **{company}** (**{job_id}**) and wanted to introduce myself.

I'm **SWE II at Apple**. Most of my recent work is **enterprise-grade AI engineering**:

• **Multi-agent orchestration** at scale (**56 agents**, domain experts, hierarchical delegation patterns)
• **RAG pipelines** (**FAISS**, hybrid retrieval) on operational data
• **Production platforms** other engineers use daily (**600+** on one macOS product)
• **Full-stack delivery** (**Python**, **React/Node** at PayPal, APIs, observability)

The **Google Cloud** FDE angle (__customer-facing discovery → launch__) is how I already work with **8 cross-functional teams** on shared tooling and incident workflows.

Happy to connect if you support hiring for Gen AI / FDE in **{job_id}**.

**Resume:** {resume_link}

Best,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "SWE II at Apple | {role} at {company}",
        "body": """Dear {first_name},

Quick note on **{role}** at **{company}** (**{job_id}**, full-time on-site).

Why I'm a fit for **Generative AI** FDE:

• **2+ years** shipping **Python** and backend systems into production (Apple, PayPal)
• **AI systems on cloud-like stacks**: pipelines, services, CI, and ops at scale
• **Vector + RAG architectures** in real products, not notebooks
• **Multi-agent** codegen and validation loops (patterns similar to **ReAct** / delegation workflows)
• Strong instinct for **LLM ops** (__tracing, cost, reliability__) from running high-volume internal tools

I've submitted my application. If you're the right contact for this req, I'd appreciate a pointer to the hiring loop.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
]
