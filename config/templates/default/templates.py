"""Email job templates. Placeholders: {first_name}, {company}, {role}, {resume_link}, {job_id}."""
from __future__ import annotations

from config.templates.signature import CANDIDATE_SIGNATURE

# Default templates when no company-specific set matches.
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
""" + CANDIDATE_SIGNATURE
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
""" + CANDIDATE_SIGNATURE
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
""" + CANDIDATE_SIGNATURE
},

]
