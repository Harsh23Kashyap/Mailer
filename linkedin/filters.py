"""Outreach placeholders: company and role."""

from __future__ import annotations

from dataclasses import dataclass

from config import settings as config


def default_role() -> str:
    return (getattr(config, "LINKEDIN_OUTREACH_ROLE", None) or "Software Engineering").strip()


@dataclass(frozen=True)
class OutreachFilters:
    company: str
    role: str

    def format_kwargs(self, *, first_name: str = "there", resume_link: str = "") -> dict[str, str]:
        return {
            "first_name": first_name or "there",
            "resume_link": resume_link or "",
            "company": self.company or "the company",
            "role": self.role or "engineering",
        }

    def for_ai(self) -> dict[str, str]:
        return {"company": self.company, "role": self.role}
