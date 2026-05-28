"""Email job templates. Placeholders: {first_name}, {company}, {role}, {resume_link}, {job_id}."""
from __future__ import annotations

from config.templates.signature import CANDIDATE_SIGNATURE

# Adobe — Computer Scientist.
JOB_TEMPLATES_ADOBE: list[dict[str, str]] = [
    {
        "subject": "Apple SWE II | {role} at {company}",
        "body": """Dear {first_name},

I'm **Harsh Kashyap**, **Software Engineer II at Apple** (ex **PayPal**), reaching out about the **{role}** role at **{company}**. I've applied on the careers site as well.

My background is **applied computer science in production**: **multi-agent AI systems**, **hybrid retrieval (RAG + FAISS)**, and platforms other engineers use every day. At Apple I **led a greenfield initiative** (__56 agents, 5 domain experts__) that generated **100K+ lines of C/C++** with **simulation-driven feedback**, cutting a multi-year LTE cycle to **~6 months**. I also built an **incident stack** for **700+ issues/month** across **8 teams**, and a **macOS** *Swift/SwiftUI* tool adopted by **600+ engineers** (**~$720K/year** savings).

That mix (**research-minded engineering**, **ML/AI in real products**, **large-scale systems**) is why **{role}** at **{company}** stood out.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Apple SWE II | Interested in {role} at {company}",
        "body": """Dear {first_name},

I came across the **{role}** opening at **{company}** and wanted to introduce myself.

I'm **SWE II at Apple**. Most of my work sits between **systems** and **applied ML**: shipping tools people rely on, not one-off prototypes. Recent projects:

• **Multi-agent codegen pipeline** for LTE (**56 agents**, domain experts, **100K+ LOC** validated in simulation)
• **Production triage platform** (**RAG**, **FAISS**, **700+ issues/month**, **8 teams**)
• **High-adoption macOS platform** (**600+ engineers**, measurable cost savings)
• Earlier **React/Node** and backend work at **PayPal**

I'm interested in **{company}** because the **{role}** track is where **CS fundamentals** meet **creative, user-facing impact** at scale.

Happy to connect if you're involved in hiring for this role.

**Resume:** {resume_link}

Best,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "SWE II at Apple | {role} at {company}",
        "body": """Dear {first_name},

Quick note: I'm applying for **{role}** at **{company}**.

I like roles where you **own hard technical problems end to end** and ship into products millions of people touch. At Apple that's meant **distributed systems**, **applied AI**, and **platform work** with a high bar for production quality.

Highlights:

• **Architected multi-agent AI** for telecom/LTE with **hybrid retrieval** and simulation loops
• **Built internal platforms** used by **600+ engineers**; **~$720K/year** impact on one macOS product
• **Incident/data workflows** at scale (**700+ issues/month**)
• **Infra automation** (lab setup *3 weeks* to *<2 days*)

I've submitted my application and wanted to reach out directly in case you can point me to the right hiring contact.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
]
