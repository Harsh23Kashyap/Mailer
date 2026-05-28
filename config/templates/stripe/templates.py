"""Email job templates. Placeholders: {first_name}, {company}, {role}, {resume_link}, {job_id}."""
from __future__ import annotations

from config.templates.signature import CANDIDATE_SIGNATURE

# Stripe — Data Platform / Data Engineering.
JOB_TEMPLATES_STRIPE: list[dict[str, str]] = [
    {
        "subject": "Apple SWE II | {role} at {company}",
        "body": """Dear {first_name},

I'm **Harsh Kashyap**, **Software Engineer II at Apple** (ex **PayPal**). I applied on the careers site for **{role}** on the **Data Platform** team in **Bengaluru** and wanted to reach out directly.

Most of my work is **large-scale distributed systems** plus data tooling other teams actually use. At Apple I **led a multi-agent setup** (__56 agents, 5 domain experts__) that generated **100K+ lines of C/C++** with **simulation-driven feedback** and pulled a multi-year LTE cycle down to **~6 months**. I also built an **incident stack** handling **700+ issues/month** across **8 teams** (**RAG**, **FAISS**, alerts), and a **macOS** **Swift/SwiftUI** platform used by **600+ engineers** (**~$720K/year** savings). Before Apple I shipped **React/Node** and backend services at PayPal.

That lines up with **Data Engineering Solutions**: trustworthy pipelines, helping product teams own their data, and using automation when incidents pile up.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Apple SWE II | Interested in {role} at {company}",
        "body": """Dear {first_name},

I saw the **{role}** posting for **Data Platform** in **Bengaluru** (full time) and wanted to introduce myself.

I'm **SWE II at Apple**. Day to day I design **services and internal platforms**, then work with other teams when production data or infra gets messy. Stripe's **Data Foundations** work (moving, storing, processing, and analyzing data) is close to what I've done on **incident pipelines**, lab telemetry, and cross-team workflows.

A few things that map to this role:

• **Data Engineering Solutions** - partnered with **8 engineering groups** on a shared triage platform; care about **reliable canonical data**
• **AI-assisted ops** - **ML/RAG** in production tooling, not demos
• **Infra automation** - cut cellular lab setup from **3 weeks** to **<2 days**

If you're involved in hiring for **Data Platform** or **Data Engineering Solutions**, I'd appreciate a pointer or a quick chat.

**Resume:** {resume_link}

Best,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "SWE II at Apple | {role} at {company}",
        "body": """Dear {first_name},

I'm applying for **{role}** at **{company}** in **Bengaluru** on the **Data Platform** team.

The posting (__configurable platforms at global scale__, partnering across finance and product, pipelines at **billions of events**) is the kind of work I want. I've maintained **APIs and services** other teams depend on (**600+ engineers** on a macOS product), worked on **large-scale distributed systems** in LTE and Apple production, and spent a lot of time on **data + AI for operations**: multi-agent codegen, **hybrid retrieval**, simulation loops, and incident workflows.

I've already submitted the application. If you know who owns this req, I'd be grateful for a nudge in the right direction.

**Resume:** {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
]
