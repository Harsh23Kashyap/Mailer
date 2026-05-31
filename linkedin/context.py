"""Company-agnostic run context: search URL, log paths, pagination."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Page

from config import settings as config
from config import environment as p2


def slugify_company(name: str) -> str:
    s = re.sub(r"[^\w\s-]", "", (name or "Company").strip())
    s = re.sub(r"[-\s]+", "_", s)
    return (s[:64] or "Company")


def search_url_for_page(base_url: str, page_num: int) -> str:
    if re.search(r"page=\d+", base_url):
        return re.sub(r"page=\d+", f"page={page_num}", base_url)
    sep = "&" if "?" in base_url else "?"
    return f"{base_url}{sep}page={page_num}"


def default_search_url() -> str:
    """variables.env LINKEDIN_OUTREACH_SEARCH_URL, else config/settings.py."""
    return (p2.LINKEDIN_OUTREACH_SEARCH_URL or "").strip()


def people_search_url(*, keywords: str, base_url: str = "") -> str:
    """Build People search URL from keywords, or return base_url if provided."""
    if (base_url or "").strip():
        return base_url.strip()
    from urllib.parse import quote_plus

    q = quote_plus((keywords or "").strip())
    if not q:
        raise ValueError("Search keywords required (position + company or --url).")
    return (
        "https://www.linkedin.com/search/results/people/"
        f"?keywords={q}&origin=GLOBAL_SEARCH_HEADER"
    )


def default_company() -> str:
    return (
        getattr(config, "LINKEDIN_OUTREACH_COMPANY", None)
        or "Company"
    ).strip()


def default_role() -> str:
    from linkedin.filters import default_role as _default_role

    return _default_role()


@dataclass
class OutreachRun:
    company: str
    role: str
    slug: str
    search_url: str

    @property
    def filters(self):
        from linkedin.filters import OutreachFilters

        return OutreachFilters(company=self.company, role=self.role)

    @property
    def log_dir(self) -> Path:
        return p2.company_log_dir(self.slug)

    @property
    def screenshot_msgs_dir(self) -> Path:
        return self.log_dir / "screenshot_msgs"

    @property
    def connect_requests_dir(self) -> Path:
        return self.log_dir / "connect_requests"

    @property
    def recruiter_csv(self) -> Path:
        return self.log_dir / "recruiter_outreach.csv"


def build_run(
    *,
    company: str | None = None,
    role: str | None = None,
    search_url: str | None = None,
    position: str | None = None,
) -> OutreachRun:
    co = (company or default_company()).strip()
    rl = (role if role is not None else default_role()).strip() or "engineering"
    url = (search_url or "").strip()
    if not url:
        url = default_search_url()
    if not url and position:
        url = people_search_url(keywords=f"{position.strip()} {co}".strip())
    if not url:
        raise ValueError(
            "Missing search URL. Set LINKEDIN_OUTREACH_SEARCH_URL in variables.env, "
            "or pass --url, or pass --position with --company."
        )
    return OutreachRun(company=co, role=rl, slug=slugify_company(co), search_url=url)


def _sleep_page(page: Page, min_sec: float, max_sec: float) -> None:
    from linkedin.browser_session import sleep

    sleep(min_sec, max_sec)


def navigate_search_page(page: Page, base_url: str, page_num: int) -> bool:
    """
    Open search results page `page_num`. Uses URL page= when present; otherwise
    loads page 1 via goto and clicks LinkedIn Next for page 2+.
    """
    if page_num == 1 or re.search(r"page=\d+", base_url):
        url = search_url_for_page(base_url, page_num)
        print(f"\nSearch page {page_num}: {url[:100]}...")
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        _sleep_page(page, p2.LINKEDIN_SEARCH_WAIT_MIN, p2.LINKEDIN_SEARCH_WAIT_MAX)
        return True

    next_btn = page.locator("button[aria-label='Next']").first
    if next_btn.count() and next_btn.is_visible():
        print(f"\nSearch page {page_num}: Next")
        next_btn.click()
        _sleep_page(page, p2.LINKEDIN_NEXT_PAGE_WAIT_MIN, p2.LINKEDIN_NEXT_PAGE_WAIT_MAX)
        return True

    print("  No Next button; stopping pagination.")
    return False
