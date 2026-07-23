"""Email job templates. Placeholders: {first_name}, {company}, {role}, {resume_link}, {job_id}."""
from __future__ import annotations

from config.templates.signature import CANDIDATE_SIGNATURE

# Databricks Backend SDE 2 (platform infrastructure, Bengaluru).
JOB_TEMPLATES_DATABRICKS: list[dict[str, str]] = [
    {
        "subject": "Apple SWE II | Backend SDE 2 (P-928) @ {company} · Bengaluru",
        "body": """Dear {first_name},

I'm a Software Engineer II at Apple, reaching out about the {role} opening in Bengaluru at {company} (posting {job_id}). I've applied on the careers site as well.

At Apple I build platform backend systems for 600+ engineers: Python/Java/C++, CI/CD (Jenkins, Docker), and ownership from design through operations. That lines up with the posting's focus on platform services at scale, cloud-agnostic infrastructure, and tooling that speeds up engineering.

Relevant work:

• Distributed systems from scratch: Led a greenfield multi-agent system (56 agents) generating and validating 100K+ lines of C/C++ for LTE Layer 2; hybrid retrieval (BM25 + dense + RRF) grounded in 3GPP specs; cut development cycles from ~3.5 years to ~6 months.
• Platform-scale backend automation: Built an LLM + RAG pipeline (FAISS, Jenkins) for incident triage (700+ incidents/month, 8 teams, 60+ engineers), cutting manual debugging and improving MTTR by ~40%.
• Infrastructure & developer experience: macOS backend tooling adopted by 600+ engineers (~$720K/year savings); led cellular lab bring-up in India, reducing setup from 3 weeks to under 2 days.
• Prior production backend: Java/Spring Boot and Python services at Apple and PayPal; SQL, REST APIs, and AWS SaaS delivery.

If you're involved in hiring for P-928, I'd like to connect about the Bengaluru platform team.

Resume: {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "Backend SDE 2 · Bengaluru | {company} ({job_id})",
        "body": """Dear {first_name},

I'm writing about the {role} role at {company} in Bengaluru (posting {job_id}).

At Apple I'm an SWE II building backend infrastructure and automation other engineers depend on: durable services, pipelines, and frameworks that scale across teams and regions.

What I'd highlight for this req:

• Python & Java backend: Production services, REST APIs, Spring Boot (intern + full-time), automation pipelines integrated with Jenkins and observability (Splunk).
• Large-scale distributed systems: Architected incident-resolution automation handling 700+ events/month across 8 teams; designed pre-validation frameworks that cut debug time from 20 minutes to under 2.
• C/C++ at scale: 100K+ LOC generated and validated in a telecom stack, relevant to performance-critical platform code (including Rust-adjacent systems work).
• SaaS/platform mindset: Tools used by 600+ engineers with high adoption; ex-PayPal on internal lending admin systems.

The posting calls out foundational infrastructure, multi-region/cloud operation, and developer-experience tooling. That's the backend work I want next.

Happy to connect if you're the right contact for P-928 or can point me to the hiring manager.

Resume: {resume_link}

Thanks,
""" + CANDIDATE_SIGNATURE + """
""",
    },
    {
        "subject": "SWE II @ Apple | {role} · Bengaluru @ {company}",
        "body": """Dear {first_name},

I'm Harsh Kashyap, Software Engineer II at Apple (ex-PayPal), B.E. CS (9.71 CGPA), applying for {role} at {company} in Bengaluru (posting {job_id}).

• I build backend systems other engineers run on: incident automation (700+ issues/month), validation frameworks, and platform tooling at 600+ engineer scale.
• 3+ years production experience in Python, Java, and C/C++, plus SQL, Docker, Jenkins, and AWS (EC2, S3, DynamoDB).
• Shipped distributed systems from scratch: multi-agent codegen pipeline, RAG-based triage with CI integration, and full lab infrastructure bring-up in India.
• Comfortable across the project lifecycle: design, implementation, deployment, and ongoing operations with senior guidance.

I've applied for {job_id} and wanted to reach out in case you support hiring for the Bengaluru backend / platform infrastructure teams.

Resume: {resume_link}

Best,
""" + CANDIDATE_SIGNATURE + """
""",
    },
]
