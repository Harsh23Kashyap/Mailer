"""Job and LinkedIn templates by company. Import via config.settings or config.templates."""

from config.templates.signature import CANDIDATE_SIGNATURE
from config.templates.default.templates import JOB_TEMPLATES
from config.templates.databricks.templates import JOB_TEMPLATES_DATABRICKS
from config.templates.stripe.templates import JOB_TEMPLATES_STRIPE
from config.templates.adobe.templates import JOB_TEMPLATES_ADOBE
from config.templates.google.templates import JOB_TEMPLATES_GOOGLE
from config.templates.palantir.templates import JOB_TEMPLATES_PALANTIR
from config.templates.linkedin import (
    OUTREACH_MSG_CONNECT,
    OUTREACH_MSG_FOLLOWUP_AFTER_ACCEPT,
    OUTREACH_MSG_FOLLOWUP_NOREPLY,
    OUTREACH_MSG_MAIN,
    OUTREACH_MSG_REPLY_APPLY_ONLINE,
    OUTREACH_MSG_REPLY_RESUME,
    OUTREACH_MSG_REPLY_ROLE_LINKS,
    OUTREACH_MSG_REPLY_WRONG_AREA,
)

__all__ = [
    "CANDIDATE_SIGNATURE",
    "JOB_TEMPLATES",
    "JOB_TEMPLATES_DATABRICKS",
    "JOB_TEMPLATES_STRIPE",
    "JOB_TEMPLATES_ADOBE",
    "JOB_TEMPLATES_GOOGLE",
    "JOB_TEMPLATES_PALANTIR",
    "OUTREACH_MSG_MAIN",
    "OUTREACH_MSG_CONNECT",
    "OUTREACH_MSG_FOLLOWUP_AFTER_ACCEPT",
    "OUTREACH_MSG_FOLLOWUP_NOREPLY",
    "OUTREACH_MSG_REPLY_ROLE_LINKS",
    "OUTREACH_MSG_REPLY_RESUME",
    "OUTREACH_MSG_REPLY_APPLY_ONLINE",
    "OUTREACH_MSG_REPLY_WRONG_AREA",
]
