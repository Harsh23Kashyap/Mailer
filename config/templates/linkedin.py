"""LinkedIn recruiter DM templates (plain text; mirrors email structure)."""
from __future__ import annotations

# Placeholders: {first_name}, {resume_link}, {company}, {role}
# LinkedIn DMs mirror JOB_TEMPLATES email format (plain text, no **). Same facts as mailer.
_OUTREACH_SIGNATURE = """Thanks,
Harsh Kashyap
Software Engineer II at Apple · 3+ years · Bangalore, India"""

_OUTREACH_ACHIEVEMENT_BULLETS = """Recently:

• macOS Platform - Built a Swift/SwiftUI tool used by 600+ engineers, saving ~$720K/year
• Incident System - Designed a system handling 700+ issues/month across 8 teams
• Multi-agent AI - 56 agents, 5 domain experts, 100K+ lines of C/C++, LTE cycles from ~3.5 years to ~6 months"""

OUTREACH_MSG_MAIN = """Hi {first_name}, hope you're doing well!

I'm a Software Engineer II at Apple, reaching out about {role} opportunities at {company} (SWE and FDE paths both interest me).

My work focuses on solving ambiguous, high-impact engineering problems and turning them into production systems.

""" + _OUTREACH_ACHIEVEMENT_BULLETS + """

I enjoy problems that need systems thinking, strong execution, and working closely with product and customers (especially relevant for FDE-style work).

I'm available to join by end of July and can start quickly if there's a fit.

Resume: {resume_link}

""" + _OUTREACH_SIGNATURE

OUTREACH_MSG_CONNECT = (
    "Hi {first_name}, hope you're doing well! I'm a Software Engineer II at Apple, "
    "exploring SWE/FDE roles at {company}. Can join by end of July, quick to start. Would love to connect."
)

OUTREACH_MSG_FOLLOWUP_AFTER_ACCEPT = """Hi {first_name}, thanks for connecting!

I'm a Software Engineer II at Apple, exploring the {role} role at {company}.

""" + _OUTREACH_ACHIEVEMENT_BULLETS + """

The way {company} approaches real-world, end-to-end problem solving aligns with how I like to work.

Resume: {resume_link}

""" + _OUTREACH_SIGNATURE

OUTREACH_MSG_FOLLOWUP_NOREPLY = """Hi {first_name}, just wanted to follow up once.

I'm still exploring {role} at {company}. Software Engineer II at Apple, with prior work at PayPal and Cisco on backend and platform systems.

Would appreciate any guidance on relevant openings or teams.

Thanks again,
Harsh Kashyap"""

OUTREACH_MSG_REPLY_ROLE_LINKS = """Thanks, {first_name}. I'll shortlist a few {company} {role} roles and share links here.

Targeting backend, platform, and infrastructure teams."""

OUTREACH_MSG_REPLY_RESUME = """Sure, sharing my resume here:
{resume_link}

Thanks for taking a look!"""

OUTREACH_MSG_REPLY_APPLY_ONLINE = """Thanks, {first_name}, I'll apply through the careers portal.

If you think there are any specific {role} teams or openings at {company} that align well with my background in backend systems, distributed systems, platform tooling, and production engineering, I'd really appreciate your guidance."""

OUTREACH_MSG_REPLY_WRONG_AREA = """No worries, thanks for letting me know.

If you happen to know the right recruiter or team for {role} roles around backend, platform, infrastructure, or developer tools at {company}, I'd really appreciate a pointer.

Thanks again!"""
