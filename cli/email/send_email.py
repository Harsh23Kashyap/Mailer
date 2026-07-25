"""
Gmail UI automation email sender (jobs-only).
LinkedIn: connection requests / extract names / 1st-degree messages.

Run (from the `Mailer/` directory):
  python3 main.py email
  python3 main.py email --preview --rows 3
  python3 main.py email --linkedin-connections
  python3 main.py email --linkedin-messages

Data: data/job_applications.csv  |  Settings: config/settings.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _reexec_with_project_venv_if_needed() -> None:
    from bootstrap_runtime import ensure_runtime_deps

    ensure_runtime_deps()


_reexec_with_project_venv_if_needed()

import argparse
import csv
import random
import re
import time
from datetime import datetime
from urllib.parse import quote_plus

from config import settings as config
from config import environment as p2

def _sf(x: float) -> float:
    """Scale delay by SLOW_FACTOR (1=normal, 0.2=5x faster, 10=10x slower)."""
    return x * getattr(config, "SLOW_FACTOR", 1)


def _schedule_preset_text(preset: str) -> str:
    mapping = {
        "tomorrow_morning": "Tomorrow morning",
        "tomorrow_afternoon": "Tomorrow afternoon",
        "monday_morning": "Monday morning",
    }
    return mapping.get((preset or "").strip().lower(), "")


def schedule_email_with_gmail_preset(sb, preset: str) -> bool:
    """
    Use Gmail's built-in "Schedule send" preset menu.
    Supported presets:
      - tomorrow_morning
      - tomorrow_afternoon
      - monday_morning
    """
    from selenium.webdriver.common.by import By

    target_text = _schedule_preset_text(preset)
    if not target_text:
        print(f"   Unknown GMAIL_SCHEDULE_PRESET='{preset}'. Falling back to Send now.")
        return False

    print(f"   Trying Gmail Schedule send preset: {target_text}")
    try:
        lower_xpath = "translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')"
        target_lower = target_text.lower()
        def _click_first_displayed(xpath_list: list[str], step_label: str) -> bool:
            for xp in xpath_list:
                try:
                    for el in sb.driver.find_elements(By.XPATH, xp):
                        try:
                            if el.is_displayed():
                                sb.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                                time.sleep(_sf(0.2))
                                sb.driver.execute_script("arguments[0].click();", el)
                                time.sleep(_sf(0.4))
                                print(f"   {step_label}")
                                return True
                        except Exception:
                            continue
                except Exception:
                    continue
            return False

        def _click_preset_anywhere() -> bool:
            preset_xpaths = []
            preset_index = None
            if target_lower == "monday morning":
                preset_xpaths.append("/html/body/div[58]/div[2]/div/div/div[2]/div/div[2]/div[3]")
                preset_index = 3
            elif target_lower == "tomorrow morning":
                preset_xpaths.append("/html/body/div[58]/div[2]/div/div/div[2]/div/div[2]/div[1]")
                preset_index = 1
            elif target_lower == "tomorrow afternoon":
                preset_xpaths.append("/html/body/div[58]/div[2]/div/div/div[2]/div/div[2]/div[2]")
                preset_index = 2
            preset_xpaths.append(
                f"//*[self::button or self::div or self::span][contains({lower_xpath}, '{target_lower}') or contains(@class,'Aj')]"
            )
            for xp in preset_xpaths:
                try:
                    for el in sb.driver.find_elements(By.XPATH, xp):
                        try:
                            txt = (el.text or "").strip().lower()
                            if el.is_displayed() and (target_lower in txt or "morning" in txt or "afternoon" in txt):
                                sb.driver.execute_script("arguments[0].click();", el)
                                time.sleep(_sf(0.6))
                                return True
                        except Exception:
                            continue
                except Exception:
                    continue

            # Index-based fallback on visible preset cards (works even when text differs by locale/date format).
            try:
                if preset_index is not None:
                    cards = sb.driver.find_elements(By.XPATH, "//div[contains(@class,'Aj')]")
                    visible_cards = []
                    for c in cards:
                        try:
                            if c.is_displayed():
                                visible_cards.append(c)
                        except Exception:
                            continue
                    if len(visible_cards) >= preset_index:
                        target_card = visible_cards[preset_index - 1]
                        sb.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", target_card)
                        time.sleep(_sf(0.2))
                        sb.driver.execute_script("arguments[0].click();", target_card)
                        time.sleep(_sf(0.6))
                        return True
            except Exception:
                pass
            return False

        arrow_xpaths = [
            "/html/body/div[34]/div[2]/div/div/div[1]/div/div[1]/div[1]/div/div/div/div[2]/div/div/div[4]/table/tbody/tr/td[2]/table/tbody/tr[2]/td/div/div/div[4]/table/tbody/tr/td[1]/div/div[2]/div[2]/div",
            "/html/body/div[28]/div[2]/div/div/div[1]/div[2]/div[1]/div[1]/div/div/div/div[2]/div/div/div[4]/table/tbody/tr/td[2]/table/tbody/tr[2]/td/div/div/div[4]/table/tbody/tr/td[1]/div/div[2]/div[2]/div",
            "//*[contains(@class,'G-asx')]",
        ]
        schedule_entry_xpaths = [
            "/html/body/div[34]/div[2]/div/div/div[1]/div/div[1]/div[1]/div/div/div/div[2]/div/div/div[7]/div/div/div",
            f"//*[(@role='menuitem' or @role='option' or @role='button' or contains(@class,'J-N-Jz')) and contains({lower_xpath}, 'schedule send')]",
            "//div[contains(@class,'J-N-Jz') and .//img[@role='menuitem'] and contains(translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'schedule send')]",
            "//div[contains(@class,'J-N-Jz') and .//img[@role='menuitem'] and contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'schedule send')]",
            "//*[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'schedule send') and (self::div or self::span)]",
        ]
        schedule_menu_visible_xpath = "//*[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'schedule send')]"

        for attempt in range(1, 7):
            print(f"   Schedule attempt {attempt}/6")

            # Strict user-requested path only: arrow -> schedule send -> preset.
            arrow_clicked = _click_first_displayed(arrow_xpaths, "Clicked send arrow")
            if not arrow_clicked:
                print("   Could not click send arrow")
                time.sleep(_sf(0.5))
                continue

            menu_open = len(sb.driver.find_elements(By.XPATH, schedule_menu_visible_xpath)) > 0
            if menu_open:
                print("   Send options menu appears open")
            else:
                print("   Send options menu not detected after arrow click")
                time.sleep(_sf(0.5))
                continue

            schedule_clicked = _click_first_displayed(schedule_entry_xpaths, "Clicked 'Schedule send'")
            if not schedule_clicked:
                print("   Could not click 'Schedule send'")
                time.sleep(_sf(0.5))
                continue

            if _click_preset_anywhere():
                print(f"   Gmail schedule preset selected: {target_text} (arrow path)")
                return True

            time.sleep(_sf(0.5))

        print(f"   Could not find preset option after retries: {target_text}")
        return False
    except Exception as e:
        print(f"   Schedule-send flow failed: {str(e)[:80]}...")
        return False


# TEMPLATE BUILDER

_NULL_LIKE = {"", "null", "none", "nil", "na", "n/a", "undefined", "-"}


def _normalize_value(value, default: str = "") -> str:
    """Convert CSV/env values to clean strings; treat NULL-like as empty."""
    if value is None:
        return default
    s = str(value).strip()
    if s.lower() in _NULL_LIKE:
        return default
    return s


def _safe_get(row: dict, key: str, default: str = "") -> str:
    return _normalize_value(row.get(key), default=default)


def _split_multi(value: str) -> list[str]:
    """Split comma/semicolon-separated fields; ignores empty/NULL-like tokens."""
    if not value:
        return []
    parts = [p.strip() for p in re.split(r"[;,]", value) if p.strip()]
    return [p for p in parts if _normalize_value(p, default="")]


def _split_emails(value: str) -> list[str]:
    """
    Split comma/semicolon-separated emails; keep only valid (contain @).
    Used when a row has multiple email guesses (e.g. first.last@x.com;j.last@x.com;firstlast@x.com).
    """
    raw = _split_multi(value)
    return [e for e in raw if "@" in e and e.strip()]


def _split_roles(value: str) -> list[str]:
    """Split role string on semicolon only, so role names can contain commas."""
    if not value:
        return []
    parts = [p.strip() for p in value.split(";") if p.strip()]
    return [p for p in parts if _normalize_value(p, default="")]


def _build_template_context(row: dict) -> tuple[dict[str, str], list[str], list[str]]:
    name = _safe_get(row, "name") or "Candidate"
    company = _safe_get(row, "company") or "your company"

    role_str = _safe_get(row, "role")
    job_id_str = _safe_get(row, "job_id")

    roles = _split_roles(role_str)
    job_ids = _split_multi(job_id_str)

    if not roles:
        roles = ["Software Engineering"]

    # Job-id mapping rules:
    # - No job_ids: show roles only
    # - 1 job_id + N roles: reuse that id for all roles
    # - N job_ids + 1 role: show all ids on that one role (joined with "/")
    # - Otherwise: match by index
    if len(job_ids) == 1 and len(roles) > 1:
        job_ids_for_roles = [job_ids[0]] * len(roles)
    elif len(job_ids) > 1 and len(roles) == 1:
        job_ids_for_roles = ["/".join(job_ids)]
    else:
        job_ids_for_roles = job_ids

    role_parts: list[str] = []
    for i in range(len(roles)):
        role_name = roles[i]
        jid = job_ids_for_roles[i] if i < len(job_ids_for_roles) and job_ids_for_roles[i] else ""
        role_parts.append(f"{role_name} ({jid})" if jid else role_name)

    role_display = (
        ", ".join(role_parts[:-1]) + " and " + role_parts[-1]
        if len(role_parts) > 1
        else role_parts[0]
    )
    # Role name(s) only, no job IDs - use in subject lines to avoid "Software Engineer 2 (200024462/...) at Microsoft"
    role_only = (
        ", ".join(roles[:-1]) + " and " + roles[-1]
        if len(roles) > 1
        else roles[0]
    )

    first_name = name.split()[0] if name else "there"
    job_id_display = job_ids_for_roles[0] if len(job_ids_for_roles) == 1 else (", ".join(job_ids) if job_ids else "")

    resume_link = (p2.RESUME_LINK or "").strip()
    airbnb_resume = getattr(p2, "RESUME_LINK_AIRBNB", "") or ""
    if "airbnb" in (company or "").strip().lower() and airbnb_resume.strip():
        resume_link = airbnb_resume.strip()

    context: dict[str, str] = {
        "first_name": first_name,
        "company": company,
        "role_display": role_display,
        "role": role_only,
        "resume_link": resume_link,
        "job_id": job_id_display,
        "job_ids": ",".join(job_ids) if job_ids else "",
    }

    return context, roles, job_ids


def _job_templates_for_company(company: str) -> list:
    """Use company-specific templates from config/templates/ when configured."""
    c = (company or "").strip().lower()
    palantir = getattr(config, "JOB_TEMPLATES_PALANTIR", None)
    if palantir and "palantir" in c:
        return palantir
    airbnb = getattr(config, "JOB_TEMPLATES_AIRBNB", None)
    if airbnb and "airbnb" in c:
        return airbnb
    databricks = getattr(config, "JOB_TEMPLATES_DATABRICKS", None)
    if databricks and "databricks" in c:
        return databricks
    stripe = getattr(config, "JOB_TEMPLATES_STRIPE", None)
    if stripe and "stripe" in c:
        return stripe
    adobe = getattr(config, "JOB_TEMPLATES_ADOBE", None)
    if adobe and "adobe" in c:
        return adobe
    google = getattr(config, "JOB_TEMPLATES_GOOGLE", None)
    if google and "google" in c:
        return google
    return config.JOB_TEMPLATES


def build_email(row: dict, index: int) -> tuple[str, str]:
    context, _, _ = _build_template_context(row)

    template = random.choice(_job_templates_for_company(context["company"]))

    subject = template["subject"].format(**context)
    body = template["body"].format(**context)

    return subject, body


# PREVIEW (NO BROWSER)

def preview_templates(rows: int = 1) -> None:
    """Print how each template renders for the first N CSV rows."""
    rows = max(1, int(rows))

    if not p2.JOBS_CSV.exists():
        print(f"job_applications.csv not found at: {p2.JOBS_CSV}")
        return

    with open(p2.JOBS_CSV, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        printed = 0
        for idx, row in enumerate(reader):
            if printed >= rows:
                break

            if None in row and row[None]:
                print("\n" + "=" * 70)
                print(f"ROW {idx + 1} - CSV COLUMN MISMATCH (extra columns detected)")
                print("Fix: wrap comma-containing fields in double quotes.")
                print("=" * 70 + "\n")
                printed += 1
                continue

            name = _safe_get(row, "name") or "Unknown"
            email = _safe_get(row, "email") or "Unknown"

            context, roles, job_ids = _build_template_context(row)

            # Same validation rules we use before sending
            if len(roles) > 1 and job_ids and len(job_ids) not in (1, len(roles)):
                print("\n" + "=" * 70)
                print(f"ROW {idx + 1} - {name} ({email})")
                print(f"ROLE COUNT = {len(roles)} | JOB_ID COUNT = {len(job_ids)}  -> INVALID")
                print("Fix: make job_id empty, a single id, or the same count as roles.")
                print("=" * 70 + "\n")
                printed += 1
                continue

            print("\n" + "=" * 70)
            print(f"ROW {idx + 1} - {name} ({email})")
            print(f"company: {context['company']}")
            print(f"role: {context['role']}")
            print(f"role_display: {context['role_display']}")
            print(f"job_id: {context['job_id'] or '(empty)'}")
            print(f"job_ids: {context['job_ids'] or '(empty)'}")
            print("=" * 70)

            for t_idx, template in enumerate(_job_templates_for_company(context["company"]), 1):
                subject = template["subject"].format(**context)
                body = template["body"].format(**context)

                print(f"\n--- TEMPLATE {t_idx} ---")
                print("\nSUBJECT:")
                print(subject)
                print("\nBODY:")
                print(body)

            print("\n" + "=" * 70 + "\n")
            printed += 1


# LOGGING HELPERS

def _write_company_contact_lists(rows: list[dict]) -> None:
    """
    Create logs/companies/<company>/people.csv from job_applications.csv.
    If the file exists, append new entries.
    """
    import re

    company_map: dict[str, list[tuple[str, str]]] = {}
    for row in rows:
        if None in row and row[None]:
            # Skip malformed rows so we don't mis-log
            continue
        name = (_safe_get(row, "name") or "").strip()
        email = (_safe_get(row, "email") or "").strip()
        company = (_safe_get(row, "company") or "").strip() or "unknown_company"

        company_map.setdefault(company, []).append((name, email))

    for company, entries in company_map.items():
        safe_company = re.sub(r"[^\w\-]+", "_", company.strip()) or "unknown_company"
        dir_path = p2.company_log_dir(safe_company)
        dir_path.mkdir(parents=True, exist_ok=True)

        file_path = dir_path / "people.csv"
        file_exists = file_path.exists()
        existing_pairs: set[tuple[str, str]] = set()
        if file_exists:
            with open(file_path, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    existing_pairs.add(
                        ((row.get("Name") or "").strip(), (row.get("Email") or "").strip())
                    )

        with open(file_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["Name", "Email"])
            for name, email in entries:
                pair = (name, email)
                if pair in existing_pairs:
                    continue
                writer.writerow([name, email])
                existing_pairs.add(pair)


_TRUE_VALUES = {"1", "true", "yes", "y", "on"}
_FALSE_VALUES = {"0", "false", "no", "n", "off"}


def _as_bool(value, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    s = str(value).strip().lower()
    if s in _TRUE_VALUES:
        return True
    if s in _FALSE_VALUES:
        return False
    return default


def _company_slug(company: str) -> str:
    return re.sub(r"[^\w\-]+", "_", (company or "").strip()) or "unknown_company"


def _resolve_jobs_fieldnames(fieldnames: list[str] | None) -> list[str]:
    resolved = [f.strip() for f in (fieldnames or []) if f and str(f).strip()]
    if not resolved:
        resolved = ["name", "email", "company", "role", "job_id"]
    for required in ("name", "email", "company", "role", "job_id"):
        if required not in resolved:
            resolved.append(required)
    return resolved


def _write_jobs_csv(rows: list[dict], fieldnames: list[str]) -> None:
    with open(p2.JOBS_CSV, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    field: _normalize_value(row.get(field), default="").strip()
                    for field in fieldnames
                }
            )


def _load_contacted_index_from_sent_log() -> dict[str, dict[str, set[str]]]:
    """
    Build company-scoped contact history from sent.log.
    We track both name and email so rows can still be matched when one field is missing.
    """
    contacted: dict[str, dict[str, set[str]]] = {}
    if not p2.SENT_LOG.exists():
        return contacted

    with open(p2.SENT_LOG, newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        for row in reader:
            if not row:
                continue

            name = _normalize_value(row[0] if len(row) > 0 else "", default="").strip().lower()
            email = _normalize_value(row[1] if len(row) > 1 else "", default="").strip().lower()
            company = _normalize_value(row[2] if len(row) > 2 else "", default="").strip()

            bucket = contacted.setdefault(_company_slug(company), {"names": set(), "emails": set()})
            if name:
                bucket["names"].add(name)
            if email:
                bucket["emails"].add(email)

    return contacted


def _clean_jobs_csv_for_repeat_policy(
    rows: list[dict], fieldnames: list[str]
) -> tuple[list[dict], int, int]:
    """
    When repeat sending is disabled:
    - drop malformed rows (extra columns from bad CSV quoting)
    - if logs/companies/<company>/ exists, skip rows already in logs/email/sent.log
    """
    contacted_index = _load_contacted_index_from_sent_log()
    cleaned_rows: list[dict] = []
    removed_repeat = 0
    removed_malformed = 0

    for row in rows:
        if None in row and row[None]:
            removed_malformed += 1
            continue

        cleaned_row = {
            field: _normalize_value(row.get(field), default="").strip()
            for field in fieldnames
        }
        company = cleaned_row.get("company", "").strip() or "unknown_company"
        company_slug = _company_slug(company)

        if p2.company_log_dir(company_slug).is_dir():
            bucket = contacted_index.get(company_slug)
            if bucket:
                name_key = cleaned_row.get("name", "").strip().lower()
                email_keys = [
                    email.strip().lower()
                    for email in _split_emails(cleaned_row.get("email", ""))
                ]
                already_contacted = (
                    (name_key and name_key in bucket["names"])
                    or any(email in bucket["emails"] for email in email_keys)
                )
                if already_contacted:
                    removed_repeat += 1
                    continue

        cleaned_rows.append(cleaned_row)

    return cleaned_rows, removed_repeat, removed_malformed

# GMAIL UI AUTOMATION

def login_gmail(sb) -> bool:
    if not p2.SENDER_EMAIL:
        print("Missing SENDER_EMAIL. Set it in variables.env.")
        return False
    if not p2.PASSWORD_EMAIL:
        print("Missing PASSWORD_EMAIL. Set it in variables.env (regular Gmail password for UI login).")
        return False

    sb.uc_open("https://accounts.google.com")
    time.sleep(_sf(2))

    sb.type("#identifierId", p2.SENDER_EMAIL)
    sb.click("#identifierNext")
    time.sleep(_sf(3))

    # After email-Next, the flow can be one of:
    #   (a) Password input appears — type password and click Next
    #   (b) Touch ID / saved-password auto-auth — skip directly to inbox
    #   (c) 2FA challenge — pause for human, then continue
    # We poll for (a) up to 20s; if it never appears, check if (b) already
    # landed us on mail.google.com. If still not, treat as (c) and let the
    # 40s verification timer cover it.
    pw_present = False
    try:
        sb.wait_for_element("input[name='Passwd']", timeout=20)
        pw_present = True
    except Exception:
        pw_present = False

    if pw_present:
        sb.type("input[name='Passwd']", p2.PASSWORD_EMAIL)
        sb.click("#passwordNext")
        print("Password submitted. If 2FA / Touch ID / OTP appears next, complete it in the browser.")
        # Password flow: 40s wait covers password + 2FA + OTP
        wait_sec = max(1, config.VERIFICATION_WAIT_SECONDS)
        print(f"   Full verification window: {wait_sec} seconds")
    else:
        # No password field — could be Touch ID, saved-password, or already in
        # an active session. Check URL to confirm we're past auth.
        time.sleep(_sf(2))
        current_url_after_email = sb.get_current_url()
        if "mail.google.com" in current_url_after_email or "myaccount.google.com" in current_url_after_email:
            print("No password field appeared — looks like you're already logged in (Touch ID / saved session).")
        else:
            print("No password field appeared and not yet on Gmail. Could be a Touch ID / 2FA / saved-credential prompt.")
            print("If a Touch ID prompt is on screen, approve it now in the browser.")
        # Touch ID / no-password flow: shorter wait, you're already past auth
        wait_sec = max(1, getattr(config, "QUICK_VERIFICATION_WAIT_SECONDS", 10))
        print(f"   Quick verification window: {wait_sec} seconds (no password field)")

    if config.AUTOMATIC_CONTINUE:
        print(f"Auto-continuing in {wait_sec} seconds...")
        for i in range(wait_sec, 0, -1):
            print(f"  Continuing in {i} seconds...", end="\r", flush=True)
            time.sleep(_sf(1))
        print("\n   Auto-continuing...")
    else:
        input("Press Enter here after you finish verification to continue...")

    time.sleep(_sf(3))
    current_url = sb.get_current_url()
    title = sb.get_page_title()

    if "myaccount.google.com" in current_url or "Gmail" in title or "mail.google.com" in current_url:
        print("Login likely successful.")
        return True

    print("Login failed or additional verification required.")
    return False


GMAIL_INBOX_URL = "https://mail.google.com/mail/u/0/#inbox"

# Backup selectors for Gmail Compose button (Gmail DOM changes over time)
COMPOSE_SELECTORS = [
    ("div[role='button'][gh='cm']", "css"),
    ("[gh='cm']", "css"),
    ("div.T-I-KE.L3[role='button']", "css"),
    ("div.T-I.T-I-KE.L3[role='button']", "css"),
    ("div[role='button'][jslog*='20510']", "css"),
    ("//div[@role='button' and contains(., 'Compose')]", "xpath"),
    ("//*[@role='button' and contains(., 'Compose')]", "xpath"),
    ("//*[contains(text(), 'Compose')]/ancestor::div[@role='button'][1]", "xpath"),
]


def _wait_for_gmail_url(sb, timeout_sec: int = 45) -> bool:
    """Poll until we're on mail.google.com; handles chrome:// extension intercepts."""
    for elapsed in range(0, timeout_sec, 2):
        url = sb.get_current_url()
        if "mail.google.com" in url:
            return True
        if "chrome://" in url or "signin-dice" in url or "chrome-signin" in url:
            print("    Browser extension (e.g. 1Password) intercepted navigation. Retrying...")
            time.sleep(2)
            sb.uc_open(GMAIL_INBOX_URL)
            time.sleep(3)
        time.sleep(2)
    return False


def _find_and_scroll_compose(sb) -> bool:
    """Try all backup selectors to find Compose button; scroll into view if found."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    for selector, sel_type in COMPOSE_SELECTORS:
        try:
            by = By.XPATH if sel_type == "xpath" else By.CSS_SELECTOR
            el = WebDriverWait(sb.driver, 10).until(
                EC.presence_of_element_located((by, selector))
            )
            sb.driver.execute_script(
                "arguments[0].scrollIntoView({block:'center'});", el
            )
            time.sleep(_sf(0.5))
            return True
        except Exception:
            continue
    return False


def open_gmail_inbox(sb) -> None:
    sb.uc_open(GMAIL_INBOX_URL)
    time.sleep(_sf(3))
    if not _wait_for_gmail_url(sb, timeout_sec=45):
        url = sb.get_current_url()
        if "chrome://" in url or "signin-dice" in url:
            raise Exception(
                "Browser never reached Gmail. A sign-in extension (e.g. 1Password) is intercepting. "
                "Disable it for this profile, or run Chrome without extensions, then retry."
            )
        raise Exception(
            f"Timed out waiting for Gmail. Current URL: {url}"
        )
    time.sleep(_sf(5))  # Gmail JS UI needs time to render
    if not _find_and_scroll_compose(sb):
        url = sb.get_current_url()
        raise Exception(
            f"Compose button not found. URL: {url}. Gmail layout may have changed."
        )


def scroll_inbox(sb) -> None:
    try:
        sb.execute_script("window.scrollBy(0, 200);")
        time.sleep(_sf(random.uniform(0.5, 1.5)))
    except Exception:
        pass


# LINKEDIN CONNECTION REQUESTS

def _linkedin_sleep(min_sec: float, max_sec: float) -> None:
    """Random delay for anti-ban; scaled by SLOW_FACTOR. Logs when > 2s."""
    delay = _sf(random.uniform(min_sec, max_sec))
    if delay >= 2.0:
        print(f"   Waiting {delay:.1f}s (random)...")
    time.sleep(delay)


def login_linkedin(sb) -> bool:
    """Log in to LinkedIn. Waits for 2FA in browser (same as Gmail flow). Returns True if login appears successful."""
    if not p2.LINKEDIN_EMAIL or not p2.LINKEDIN_PASSWORD:
        print("Missing LINKEDIN_EMAIL or LINKEDIN_PASSWORD. Set them in variables.env.")
        return False

    sb.uc_open("https://www.linkedin.com/login")
    time.sleep(_sf(2))

    try:
        sb.wait_for_element("#username", timeout=15)
        sb.type("#username", p2.LINKEDIN_EMAIL)
        sb.type("#password", p2.LINKEDIN_PASSWORD)
        sb.click("button[type='submit']")
    except Exception as e:
        print(f"LinkedIn login form failed: {e}")
        return False

    print("If prompted for 2FA or verification, complete it now in the browser.")

    if config.AUTOMATIC_CONTINUE:
        wait_sec = max(1, int(_sf(config.VERIFICATION_WAIT_SECONDS)))
        print(f"Auto-continuing in {wait_sec} seconds...")
        for i in range(wait_sec, 0, -1):
            print(f"  Continuing in {i} seconds...", end="\r", flush=True)
            time.sleep(_sf(1))
        print("\n   Auto-continuing...")
    else:
        input("Press Enter here after you finish 2FA/verification to continue...")

    time.sleep(_sf(3))
    current_url = sb.get_current_url()
    if "linkedin.com/feed" in current_url or "linkedin.com/in/" in current_url or "linkedin.com/mynetwork" in current_url:
        print("LinkedIn login likely successful.")
        return True
    if "checkpoint" in current_url or "challenge" in current_url:
        print("LinkedIn may still be on a verification step. Proceeding anyway; script may fail if not logged in.")
    return True


def _linkedin_find_connect_buttons(sb):
    """Find visible 'Connect' buttons on the current LinkedIn people search page. Returns list of WebElements."""
    from selenium.webdriver.common.by import By

    buttons = []

    def add_candidates(candidates):
        for el in candidates:
            try:
                if el and el.is_displayed() and el.is_enabled() and el not in buttons:
                    # Exclude "Message", "Pending", "Following" - only want Connect/Invite
                    aria = (el.get_attribute("aria-label") or "")
                    raw_text = (el.text or "").strip()
                    if "Message" in aria or "Message" in raw_text:
                        continue
                    if "Pending" in aria or "Pending" in raw_text:
                        continue
                    if "Following" in aria or "Follow" == raw_text:
                        continue
                    buttons.append(el)
            except Exception:
                continue

    # 1) aria-label contains "Invite" (LinkedIn uses "Invite [Name] to connect")
    try:
        candidates = sb.driver.find_elements(By.CSS_SELECTOR, "[aria-label*='Invite']")
        add_candidates(candidates)
    except Exception:
        pass
    if buttons:
        return buttons

    # 2) aria-label contains "Connect" (exact or partial)
    try:
        candidates = sb.driver.find_elements(By.CSS_SELECTOR, "button[aria-label*='Connect']")
        add_candidates(candidates)
    except Exception:
        pass
    if buttons:
        return buttons

    # 3) button with span that contains text "Connect" (normalize-space for whitespace)
    try:
        candidates = sb.driver.find_elements(By.XPATH, "//button[.//span[contains(normalize-space(.), 'Connect')]]")
        add_candidates(candidates)
    except Exception:
        pass
    if buttons:
        return buttons

    # 4) Any element with role=button and visible text "Connect"
    try:
        candidates = sb.driver.find_elements(By.XPATH, "//*[@role='button' and contains(normalize-space(.), 'Connect')]")
        add_candidates(candidates)
    except Exception:
        pass
    if buttons:
        return buttons

    # 5) span with text "Connect" then use the clickable parent (button or div with role)
    try:
        spans = sb.driver.find_elements(By.XPATH, "//span[normalize-space(.)='Connect']")
        for sp in spans:
            try:
                parent = sp.find_element(By.XPATH, "./ancestor::button | ./ancestor::*[@role='button'][1]")
                if parent and parent.is_displayed() and parent.is_enabled() and parent not in buttons:
                    buttons.append(parent)
            except Exception:
                continue
    except Exception:
        pass

    return buttons


def _linkedin_send_connection_and_dismiss_note(sb) -> bool:
    """
    After clicking Connect, handle the 'Add a note to your invitation?' modal:
    - If config.LINKEDIN_CONNECTION_NOTE is set: type it in the note field and click Send.
    - Else: click 'Send without a note' (button with aria-label="Send without a note").
    Returns True if the modal was handled.
    """
    _linkedin_sleep(getattr(p2, "LINKEDIN_MODAL_WAIT_MIN", 3), getattr(p2, "LINKEDIN_MODAL_WAIT_MAX", 6))
    try:
        from selenium.webdriver.common.by import By

        custom_note = (getattr(config, "LINKEDIN_CONNECTION_NOTE", None) or "").strip()

        if custom_note:
            # Find the note textarea and type, then click Send
            for selector in [
                "textarea[placeholder*='note']",
                "textarea[placeholder*='Message']",
                "textarea[aria-label*='note']",
                "div[contenteditable='true'][aria-label*='note']",
                "textarea",
            ]:
                try:
                    textareas = sb.driver.find_elements(By.CSS_SELECTOR, selector)
                    for ta in textareas:
                        if ta.is_displayed():
                            ta.click()
                            time.sleep(_sf(0.3))
                            ta.clear()
                            ta.send_keys(custom_note)
                            time.sleep(_sf(0.5))
                            for send_text in ("Send", "Send invitation", "Submit"):
                                try:
                                    send_btn = sb.driver.find_elements(
                                        By.XPATH,
                                        f"//button[.//span[contains(normalize-space(.), '{send_text}')]]",
                                    )
                                    for b in send_btn:
                                        if b.is_displayed() and b.is_enabled():
                                            b.click()
                                            time.sleep(_sf(1))
                                            return True
                                except Exception:
                                    continue
                            break
                except Exception:
                    continue

        # Wait for modal to fully appear and dismiss any overlays
        time.sleep(_sf(2))
        try:
            # Hide overlay that intercepts clicks (interop-outlet)
            sb.driver.execute_script("""
                var overlay = document.getElementById('interop-outlet');
                if (overlay) overlay.style.display = 'none';
            """)
        except Exception:
            pass

        # "Send without a note" - try every possible way, prioritizing JS click to bypass interception
        def try_click(el):
            if not el:
                return False
            try:
                # Always try JS click first (bypasses interception)
                sb.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                time.sleep(_sf(0.3))
                sb.driver.execute_script("arguments[0].click();", el)
                time.sleep(_sf(1))
                return True
            except Exception:
                try:
                    if el.is_displayed() and el.is_enabled():
                        el.click()
                        time.sleep(_sf(1))
                        return True
                except Exception:
                    pass
            return False

        # Wait for modal button to be present
        try:
            sb.wait_for_element_visible("button[aria-label='Send without a note']", timeout=8)
        except Exception:
            pass

        # User-provided selectors (try these first)
        # 1) Button by ID ember51
        try:
            btn = sb.driver.find_element(By.XPATH, "//*[@id='ember51']")
            if try_click(btn):
                return True
        except Exception:
            pass

        # 2) Absolute XPath to span: /html/body/div/div[4]//div/div[1]/div/div/div[3]/button[2]/span
        try:
            span = sb.driver.find_element(By.XPATH, "/html/body/div/div[4]//div/div[1]/div/div/div[3]/button[2]/span")
            if try_click(span):
                return True
            # Or click parent button
            parent = span.find_element(By.XPATH, "./ancestor::button[1]")
            if try_click(parent):
                return True
        except Exception:
            pass

        # 3) Button with classes: artdeco-button artdeco-button--2 artdeco-button--primary ember-view ml1
        try:
            for btn in sb.driver.find_elements(By.CSS_SELECTOR, "button.artdeco-button.artdeco-button--primary"):
                if "Send without a note" in (btn.get_attribute("aria-label") or "") or "Send without a note" in (btn.text or ""):
                    if try_click(btn):
                        return True
        except Exception:
            pass

        # Standard selectors
        # 4) Button by exact CSS aria-label
        try:
            btn = sb.driver.find_element(By.CSS_SELECTOR, "button[aria-label='Send without a note']")
            if try_click(btn):
                return True
        except Exception:
            pass

        # 5) Button by XPath aria-label
        try:
            btn = sb.driver.find_element(By.XPATH, "//button[@aria-label='Send without a note']")
            if try_click(btn):
                return True
        except Exception:
            pass

        # 6) Span with class artdeco-button__text and text "Send without a note"
        try:
            for span in sb.driver.find_elements(By.CSS_SELECTOR, "span.artdeco-button__text"):
                if span.is_displayed() and "Send without a note" in (span.text or ""):
                    if try_click(span):
                        return True
                    # Try parent button
                    try:
                        parent = span.find_element(By.XPATH, "./ancestor::button[1]")
                        if try_click(parent):
                            return True
                    except Exception:
                        pass
        except Exception:
            pass

        # 7) Span by XPath (class + text)
        try:
            for span in sb.driver.find_elements(By.XPATH, "//span[contains(@class, 'artdeco-button__text') and contains(normalize-space(.), 'Send without a note')]"):
                if span.is_displayed():
                    if try_click(span):
                        return True
                    try:
                        parent = span.find_element(By.XPATH, "./ancestor::button[1]")
                        if try_click(parent):
                            return True
                    except Exception:
                        pass
        except Exception:
            pass

        # 8) Button containing span.artdeco-button__text with that text
        try:
            for btn in sb.driver.find_elements(By.XPATH, "//button[.//span[contains(@class, 'artdeco-button__text') and contains(normalize-space(.), 'Send without a note')]]"):
                if try_click(btn):
                    return True
        except Exception:
            pass

        # 9) Any button with class artdeco-button--primary whose text contains "Send without a note"
        try:
            for btn in sb.driver.find_elements(By.CSS_SELECTOR, "button.artdeco-button--primary"):
                if btn.is_displayed() and "Send without a note" in (btn.text or ""):
                    if try_click(btn):
                        return True
        except Exception:
            pass

        # 10) Partial aria-label
        for sel in ["button[aria-label*='Send without']", "button[aria-label*='without a note']"]:
            try:
                for el in sb.driver.find_elements(By.CSS_SELECTOR, sel):
                    if try_click(el):
                        return True
            except Exception:
                pass

        # 11) Any element with visible text "Send without a note" that is clickable
        try:
            for el in sb.driver.find_elements(By.XPATH, "//*[contains(normalize-space(.), 'Send without a note') and (self::button or self::span or self::a)]"):
                if el.is_displayed() and el.is_enabled():
                    if try_click(el):
                        return True
        except Exception:
            pass
    except Exception:
        pass
    return False


def _linkedin_extract_name_for_button(sb, btn) -> tuple[str, str]:
    """
    Best-effort extraction of the profile name associated with a Connect button.
    Returns (first_name, last_name) - may be empty strings if not found.
    """
    try:
        from selenium.webdriver.common.by import By
        import re

        # 1) Try parsing aria-label on the button itself, e.g. "Invite John Doe to connect"
        aria_label = (btn.get_attribute("aria-label") or "").strip()
        if aria_label:
            # Look for the name part between "Invite"/"Connect" and "to connect"
            m = re.search(
                r"(?:Invite|Connect)\s+(?:with\s+)?(.+?)(?:\s+to connect|\s*$)",
                aria_label,
                flags=re.IGNORECASE,
            )
            if m:
                name_part = m.group(1).strip()
                # Drop pronoun/extra info in parentheses, e.g. "John Doe (He/Him)"
                name_part = re.sub(r"\s*\(.*?\)\s*", " ", name_part).strip()
                if name_part:
                    parts = name_part.split()
                    first_name = parts[0]
                    last_name = " ".join(parts[1:]) if len(parts) > 1 else ""
                    return first_name, last_name

        # Try to locate the result card that contains this button
        try:
            card = btn.find_element(
                By.XPATH,
                "./ancestor::li[1] | ./ancestor::div[contains(@class,'reusable-search__result-container')][1]",
            )
        except Exception:
            card = None

        search_roots = [card] if card is not None else []

        # Fallback: search globally near visible Connect buttons if we have no card
        if not search_roots:
            search_roots.append(sb.driver)

        # 2) User-provided XPath / <a> pattern inside the card:
        #    //*[@id="workspace"]/div/div/div/div[1]/div/div/div/div[1]/div[1]/div[1]/a/div/div[1]/div[1]/p/a
        # Try to find anchor(s) with those obfuscated classes and non-empty text.
        full_name = ""
        for root in search_roots:
            try:
                # Prefer the more stable "contains(@class, 'a9f16aef')" style
                anchors = root.find_elements(
                    By.XPATH,
                    ".//a[contains(@class,'a9f16aef') or contains(@class,'ef068657')]",
                )
            except Exception:
                anchors = []
            for a in anchors:
                try:
                    text = (a.text or "").strip()
                except Exception:
                    text = ""
                if text and len(text.split()) >= 1:
                    full_name = text
                    break
            if full_name:
                break

        # 3) Generic fallbacks using typical LinkedIn people search name containers
        if not full_name:
            name_selectors = [
                "span.entity-result__title-text span[dir='ltr']",
                "span[dir='ltr']",
                "a.app-aware-link span[dir='ltr']",
                "span[aria-hidden='true']",
            ]

            for root in search_roots:
                for sel in name_selectors:
                    try:
                        candidates = root.find_elements(By.CSS_SELECTOR, sel)
                    except Exception:
                        continue
                    for el in candidates:
                        try:
                            text = (el.text or "").strip()
                        except Exception:
                            text = ""
                        if text and len(text.split()) >= 1:
                            full_name = text
                            break
                    if full_name:
                        break
                if full_name:
                    break

        if not full_name:
            return "", ""

        parts = full_name.split()
        first_name = parts[0]
        last_name = " ".join(parts[1:]) if len(parts) > 1 else ""
        return first_name, last_name
    except Exception:
        return "", ""


def _linkedin_run_connection_search(
    sb,
    position: str,
    company: str,
    pages: int,
    log_rows: list[tuple[str, str, str]] | None = None,
    send_requests: bool = True,
) -> dict:
    """
    Already logged in. Search for \"{position} {company}\", filter People, send connection requests for up to `pages` pages.
    Returns dict with sent_count, skipped_count, failed_count.
    """
    query = f"{position} {company}".strip()
    if not query:
        return {"sent_count": 0, "skipped_count": 0, "failed_count": 0}

    encoded = quote_plus(query)
    search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded}"
    print(f"\n🔍 Opening people search: {query!r}")
    sb.uc_open(search_url)
    _linkedin_sleep(getattr(p2, "LINKEDIN_SEARCH_WAIT_MIN", 8), getattr(p2, "LINKEDIN_SEARCH_WAIT_MAX", 18))

    # Ensure we're on People results (URL already has /people/; sometimes a filter bar appears)
    try:
        from selenium.webdriver.common.by import By
        people_btn = sb.driver.find_elements(By.XPATH, "//button[.//span[text()='People']]") or sb.driver.find_elements(By.XPATH, "//span[text()='People']/ancestor::button")
        if people_btn and people_btn[0].is_displayed():
            people_btn[0].click()
            _linkedin_sleep(1.5, 3.5)
    except Exception:
        pass

    sent_count = 0
    skipped_count = 0
    failed_count = 0

    for page_num in range(pages):
        print(f"\n--- Page {page_num + 1}/{pages} ---")
        _linkedin_sleep(getattr(p2, "LINKEDIN_PAGE_BEFORE_SCROLL_MIN", 1.5), getattr(p2, "LINKEDIN_PAGE_BEFORE_SCROLL_MAX", 4.0))

        # Scroll results so lazy-loaded Connect buttons are in the DOM
        try:
            sb.driver.execute_script("window.scrollTo(0, document.body.scrollHeight / 2);")
            _linkedin_sleep(getattr(p2, "LINKEDIN_SCROLL_PAUSE_MIN", 0.8), getattr(p2, "LINKEDIN_SCROLL_PAUSE_MAX", 2.5))
            sb.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            _linkedin_sleep(getattr(p2, "LINKEDIN_SCROLL_PAUSE_MIN", 0.8), getattr(p2, "LINKEDIN_SCROLL_PAUSE_MAX", 2.5))
            sb.driver.execute_script("window.scrollTo(0, 0);")
            _linkedin_sleep(getattr(p2, "LINKEDIN_SCROLL_PAUSE_MIN", 0.8), getattr(p2, "LINKEDIN_SCROLL_PAUSE_MAX", 2.5))
        except Exception:
            pass

        connections_this_page = 0
        processed_buttons = []
        while connections_this_page < p2.LINKEDIN_MAX_CONNECTIONS_PER_PAGE:
            connect_buttons = _linkedin_find_connect_buttons(sb)
            if not connect_buttons:
                if connections_this_page == 0:
                    print("  No 'Connect' buttons found on this page.")
                break
            try:
                # Pick the first button we haven't processed yet
                btn = None
                for candidate in connect_buttons:
                    if candidate not in processed_buttons:
                        btn = candidate
                        break
                if btn is None:
                    # Nothing new to do on this page
                    break
                processed_buttons.append(btn)

                try:
                    sb.driver.execute_script("""
                        var overlay = document.getElementById('interop-outlet');
                        if (overlay) overlay.style.display = 'none';
                    """)
                except Exception:
                    pass
                sb.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                _linkedin_sleep(getattr(p2, "LINKEDIN_BEFORE_CLICK_MIN", 0.3), getattr(p2, "LINKEDIN_BEFORE_CLICK_MAX", 1.2))

                if send_requests:
                    try:
                        sb.driver.execute_script("arguments[0].click();", btn)
                    except Exception:
                        btn.click()
                    _linkedin_send_connection_and_dismiss_note(sb)
                    sent_count += 1
                    print(f"   Connection request sent ({sent_count} total)")
                else:
                    print("   Extract-only mode: not sending connection request.")

                connections_this_page += 1

                # Optional: capture name for logging when requested
                if log_rows is not None:
                    first_name, last_name = _linkedin_extract_name_for_button(sb, btn)
                    log_rows.append((position, first_name, last_name))
            except Exception as e:
                failed_count += 1
                print(f"   Failed to click Connect: {e}")
            _linkedin_sleep(p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS, p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS)

        if page_num < pages - 1:
            try:
                from selenium.webdriver.common.by import By
                next_btn = sb.driver.find_elements(By.CSS_SELECTOR, "button[aria-label='Next']")
                if not next_btn:
                    next_btn = sb.driver.find_elements(By.XPATH, "//button[.//span[text()='Next']]")
                if next_btn and next_btn[0].is_displayed():
                    next_btn[0].click()
                    _linkedin_sleep(getattr(p2, "LINKEDIN_NEXT_PAGE_WAIT_MIN", 3), getattr(p2, "LINKEDIN_NEXT_PAGE_WAIT_MAX", 7))
                else:
                    print("  No 'Next' button; stopping pagination.")
                    break
            except Exception as e:
                print(f"  Could not go to next page: {e}")
                break

    return {"sent_count": sent_count, "skipped_count": skipped_count, "failed_count": failed_count}


def send_linkedin_connections(sb, position: str, company: str, pages: int) -> dict:
    """
    Log in to LinkedIn (if not already), search for \"{position} {company}\", filter People,
    and send connection requests for up to `pages` pages.
    Returns dict with sent_count, skipped_count, failed_count.
    """
    if not login_linkedin(sb):
        return {"sent_count": 0, "skipped_count": 0, "failed_count": 0}
    return _linkedin_run_connection_search(sb, position=position, company=company, pages=pages)


def find_and_type_to_field(sb, to_email: str) -> bool:
    print("   Looking for 'To' field...")

    print("   Trying JavaScript method for 'To' field...")
    try:
        js_code = """
        var inputs = document.querySelectorAll('input[aria-label="To recipients"]');
        for (var i = 0; i < inputs.length; i++) {
            if (inputs[i].offsetParent !== null) {
                inputs[i].focus();
                inputs[i].value = arguments[0];
                inputs[i].dispatchEvent(new Event('input', { bubbles: true }));
                return true;
            }
        }
        return false;
        """
        result = sb.execute_script(js_code, to_email)
        if result:
            print("   JavaScript method succeeded for 'To' field")
            time.sleep(_sf(0.3))
            return True
        else:
            print("   JavaScript method found no visible 'To' field")
    except Exception as e:
        print(f"   JavaScript method failed: {str(e)[:50]}...")

    selectors = [
        "input[role='combobox'][aria-label='To recipients']",
        "input[aria-label='To recipients']",
        "input.agP.aFw[aria-label='To recipients']",
        "input[type='text'][aria-label='To recipients']",
        "input[role='combobox'][type='text'][aria-label='To recipients']",
        "input.agP[aria-label='To recipients']",
    ]

    print("   Trying selector fallbacks for 'To' field...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"   Trying selector {idx}/{len(selectors)} for 'To' field (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"   Found 'To' field with selector {idx}")

            try:
                print("    Clicking 'To' field to focus...")
                sb.click(selector)
                time.sleep(_sf(0.2))
            except Exception as e:
                print(f"    Could not click 'To' field (continuing anyway): {e}")

            print(f"    Typing email address: {to_email}")
            sb.type(selector, to_email)
            print("   Successfully filled 'To' field")
            return True

        except Exception as e:
            print(f"   Selector {idx} failed: {str(e)[:50]}...")
            continue

    print("   Trying final fallback: searching all inputs with 'To' in aria-label...")
    try:
        all_inputs = sb.find_elements("input[aria-label*='To']")
        for inp in all_inputs:
            try:
                if inp.is_displayed():
                    print("    Clicking found input...")
                    inp.click()
                    time.sleep(_sf(0.2))
                    print(f"    Typing email: {to_email}")
                    inp.send_keys(to_email)
                    print("   Final fallback succeeded for 'To' field")
                    return True
            except Exception:
                continue
        print("   Final fallback found no usable input")
    except Exception as e:
        print(f"   Final fallback failed: {str(e)[:50]}...")

    raise Exception("Could not find or interact with 'To' field after trying all strategies")


def find_and_type_cc_field(sb, cc_emails: list[str]) -> bool:
    """Type CC emails. Cc field may need to be expanded by clicking 'Cc' link first."""
    if not cc_emails:
        return True
    cc_str = ", ".join(cc_emails)
    print(f"   Adding CC: {cc_str[:60]}{'...' if len(cc_str) > 60 else ''}")

    # Click "Cc" link to expand CC row (Gmail: span with aria-label="Add Cc recipients ‪(⌘⇧C)‬")
    clicked = False
    for sel in ["[aria-label*='Add Cc recipients']", "[data-tooltip*='Add Cc recipients']"]:
        try:
            el = sb.driver.find_element("css selector", sel)
            if el.is_displayed():
                el.click()
                clicked = True
                break
        except Exception:
            continue
    if not clicked:
        try:
            clicked = sb.execute_script(
                "var e=document.querySelector('[aria-label*=\"Add Cc recipients\"]'); if(e){e.click();return true;} return false;"
            )
        except Exception:
            pass
    if clicked:
        time.sleep(_sf(0.8))  # Wait for CC row to expand

    # Wait for CC input (Gmail uses aria-label="CC recipients" - caps)
    try:
        sb.wait_for_element_visible("input[aria-label='CC recipients']", timeout=3)
    except Exception:
        pass

    # Fill CC input (Gmail: aria-label="CC recipients")
    try:
        js_code = """
        var inputs = document.querySelectorAll('input[aria-label="CC recipients"]');
        for (var i = 0; i < inputs.length; i++) {
            if (inputs[i].offsetParent !== null) {
                inputs[i].focus();
                inputs[i].value = arguments[0];
                inputs[i].dispatchEvent(new Event('input', { bubbles: true }));
                return true;
            }
        }
        return false;
        """
        if sb.execute_script(js_code, cc_str):
            print("   Successfully filled CC field (JavaScript)")
            return True
    except Exception:
        pass

    # Selenium fallback: fill CC input (Gmail uses aria-label="CC recipients")
    from selenium.webdriver.common.by import By
    for selector in [
        "input[aria-label='CC recipients']",
        "input[aria-label='Cc recipients']",
        "input[aria-label*='CC recipients']",
    ]:
        try:
            el = sb.driver.find_element(By.CSS_SELECTOR, selector)
            if el.is_displayed():
                el.click()
                time.sleep(_sf(0.2))
                el.send_keys(cc_str)
                print("   Successfully filled CC field")
                return True
        except Exception:
            continue
    print("    Could not find CC field; sending To only")
    return False


def find_and_type_subject_field(sb, subject: str) -> bool:
    print("   Looking for 'Subject' field...")

    print("   Trying JavaScript method for 'Subject' field...")
    try:
        js_code = """
        var inputs = document.querySelectorAll('input[name="subjectbox"]');
        if (inputs.length === 0) {
            inputs = document.querySelectorAll('input[aria-label*="Subject"]');
        }
        for (var i = 0; i < inputs.length; i++) {
            if (inputs[i].offsetParent !== null) {
                inputs[i].focus();
                inputs[i].value = arguments[0];
                inputs[i].dispatchEvent(new Event('input', { bubbles: true }));
                return true;
            }
        }
        return false;
        """
        result = sb.execute_script(js_code, subject)
        if result:
            print("   JavaScript method succeeded for 'Subject' field")
            time.sleep(_sf(0.3))
            return True
        else:
            print("   JavaScript method found no visible 'Subject' field")
    except Exception as e:
        print(f"   JavaScript method failed: {str(e)[:50]}...")

    selectors = [
        "input[name='subjectbox'][aria-label='Subject']",
        "input.aoT[name='subjectbox']",
        "input[name='subjectbox']",
        "input.aoT[aria-label='Subject']",
        "input[aria-label='Subject']",
        "input[placeholder='Subject']",
        "input[placeholder*='Subject']",
        "input[type='text'][name='subjectbox']",
    ]

    print("   Trying selector fallbacks for 'Subject' field...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"   Trying selector {idx}/{len(selectors)} for 'Subject' field (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"   Found 'Subject' field with selector {idx}")

            try:
                print("    Clicking 'Subject' field to focus...")
                sb.click(selector)
                time.sleep(_sf(0.2))
            except Exception as e:
                print(f"    Could not click 'Subject' field (continuing anyway): {e}")

            print(f"    Typing subject: {subject[:50]}...")
            sb.type(selector, subject)
            print("   Successfully filled 'Subject' field")
            return True

        except Exception as e:
            print(f"   Selector {idx} failed: {str(e)[:50]}...")
            continue

    print("   Trying final fallback: searching all inputs for 'Subject'...")
    try:
        all_inputs = sb.find_elements("input")
        for inp in all_inputs:
            try:
                if inp.is_displayed():
                    placeholder = inp.get_attribute("placeholder") or ""
                    aria_label = inp.get_attribute("aria-label") or ""
                    name = inp.get_attribute("name") or ""
                    if "subject" in placeholder.lower() or "subject" in aria_label.lower() or "subjectbox" in name.lower():
                        print("    Clicking found input...")
                        inp.click()
                        time.sleep(_sf(0.2))
                        print(f"    Typing subject: {subject[:50]}...")
                        inp.send_keys(subject)
                        print("   Final fallback succeeded for 'Subject' field")
                        return True
            except Exception:
                continue
        print("   Final fallback found no usable input")
    except Exception as e:
        print(f"   Final fallback failed: {str(e)[:50]}...")

    raise Exception("Could not find or interact with 'Subject' field after trying all strategies")


def _parse_formatted_segments(body: str) -> list[tuple[str, str]]:
    """Parse body into (format, text) segments.

    Supported markers (order matters — most-specific first):
      __**x**__  bold + underline
      **x**      bold
      __x__      underline
      *x*        italic (single asterisk, e.g. *Paper Title*)
      _x_        italic (single underscore, legacy)
    """
    import re
    segments = []
    pos = 0
    # Match __**x**__ first (bold+underline), then **x**, __x__, *x*, _x_
    pattern = r"__\*\*(.+?)\*\*__|\*\*(.+?)\*\*|__(.+?)__|\*([^*\n]+?)\*|_(.+?)_"
    for m in re.finditer(pattern, body):
        if m.start() > pos:
            segments.append(("normal", body[pos : m.start()]))
        if m.group(1) is not None:
            segments.append(("bold_underline", m.group(1)))
        elif m.group(2) is not None:
            segments.append(("bold", m.group(2)))
        elif m.group(3) is not None:
            segments.append(("underline", m.group(3)))
        elif m.group(4) is not None:
            segments.append(("italic", m.group(4)))
        else:
            segments.append(("italic", m.group(5)))
        pos = m.end()
    if pos < len(body):
        segments.append(("normal", body[pos:]))
    if not segments:
        segments.append(("normal", body))
    return segments


def _type_formatted_body(sb, element, body: str) -> bool:
    """Type body with **bold** and *italic* applied via Cmd+B / Cmd+I. Falls back to plain if no markers."""
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains
    import platform

    segments = _parse_formatted_segments(body)
    has_formatting = any(s[0] != "normal" for s in segments)
    if not has_formatting:
        return False

    mod_key = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL

    def send_fmt(cmd_char: str):
        ActionChains(sb.driver).key_down(mod_key).send_keys(cmd_char).key_up(mod_key).perform()
        time.sleep(_sf(0.05))

    try:
        # Use JS focus + Home key to put cursor at position 0 of the empty body.
        # Click alone sometimes leaves the cursor at the end of the (now-cleared)
        # line, which would prepend new text to old whitespace.
        sb.execute_script("arguments[0].focus();", element)
        time.sleep(_sf(0.1))
        from selenium.webdriver.common.action_chains import ActionChains
        ActionChains(sb.driver).key_down(mod_key).send_keys(Keys.HOME).key_up(mod_key).perform()
        time.sleep(_sf(0.1))
        for fmt, text in segments:
            if fmt == "bold":
                send_fmt("b")
            elif fmt == "italic":
                send_fmt("i")
            elif fmt == "underline":
                send_fmt("u")
            elif fmt == "bold_underline":
                send_fmt("b")
                send_fmt("u")
            for char in text:
                if char == "\n":
                    element.send_keys(Keys.RETURN)
                else:
                    element.send_keys(char)
            if fmt in ("bold", "italic", "underline", "bold_underline"):
                if fmt == "bold_underline":
                    send_fmt("u")
                    send_fmt("b")
                else:
                    send_fmt("b" if fmt == "bold" else "i" if fmt == "italic" else "u")
        sb.driver.execute_script(
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
            element,
        )
        return True
    except Exception:
        return False


def _try_innertext_body(sb, element, body: str) -> bool:
    """Use innerText (no Trusted Types). Fast, plain text only."""
    sb.execute_script(
        """
        var el = arguments[0];
        el.focus();
        el.innerText = arguments[1];
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        """,
        element,
        body,
    )
    return True


def _paste_body_via_clipboard(sb, body: str, element) -> bool:
    """Paste body via system clipboard + Ctrl/Cmd+V. Bypasses Trusted Types."""
    import platform
    try:
        import pyperclip
        pyperclip.copy(body)
    except ImportError:
        import subprocess
        try:
            if platform.system() == "Darwin":
                subprocess.run(["pbcopy"], input=body.encode("utf-8"), check=True)
            elif platform.system() == "Linux":
                subprocess.run(["xclip", "-selection", "clipboard"], input=body.encode("utf-8"), check=True)
            else:
                return False
        except (FileNotFoundError, subprocess.CalledProcessError):
            return False
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains
    paste_key = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL
    try:
        element.click()
        time.sleep(_sf(0.15))
        ActionChains(sb.driver).key_down(paste_key).send_keys("v").key_up(paste_key).perform()
        time.sleep(_sf(0.2))
        sb.driver.execute_script(
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
            element,
        )
        return True
    except Exception:
        return False


def _clear_body_field(sb, element) -> None:
    """Clear the body field: select all + delete.

    Gmail's compose box pre-populates with the user's saved signature
    ("Warmly, Harsh Kashyap," or similar). Without clearing first, any new
    body content gets APPENDED to the signature. Cmd+A + Delete works
    regardless of Gmail's compose mode (plain text or rich text).
    """
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.common.action_chains import ActionChains
    import platform

    try:
        element.click()
        time.sleep(_sf(0.2))
    except Exception:
        pass

    mod_key = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL
    try:
        ActionChains(sb.driver).key_down(mod_key).send_keys('a').key_up(mod_key).perform()
        time.sleep(_sf(0.1))
        element.send_keys(Keys.DELETE)
        time.sleep(_sf(0.15))
    except Exception:
        pass


def find_and_type_body_field(sb, body: str) -> bool:
    from selenium.webdriver.common.keys import Keys

    print("   Looking for 'Body' field...")

    has_fmt = any(s[0] != "normal" for s in _parse_formatted_segments(body))
    if not has_fmt:
        print("   Trying innerText (no Trusted Types)...")
        try:
            result = sb.execute_script(
                """
                var bodies = document.querySelectorAll('div[aria-label="Message Body"]');
                for (var i = 0; i < bodies.length; i++) {
                    if (bodies[i].offsetParent !== null) {
                        bodies[i].focus();
                        bodies[i].innerText = arguments[0];
                        bodies[i].dispatchEvent(new Event('input', { bubbles: true }));
                        bodies[i].dispatchEvent(new Event('change', { bubbles: true }));
                        return true;
                    }
                }
                return false;
                """,
                body,
            )
            if result:
                print("   innerText succeeded for 'Body' field")
                time.sleep(_sf(0.2))
                return True
        except Exception as e:
            print(f"   innerText failed: {str(e)[:60]}...")

    selectors = [
        "div[aria-label='Message Body'][contenteditable='true'][role='textbox']",
        "div[g_editable='true'][contenteditable='true'][aria-label='Message Body']",
        "div[aria-label='Message Body'][contenteditable='true']",
        "div[aria-label='Message Body'][role='textbox']",
        "div[aria-label='Message Body']",
        "div[g_editable='true'][aria-label='Message Body']",
        "div.Am[aria-label='Message Body']",
        "div.editable[aria-label='Message Body']",
    ]

    print("   Trying selector fallbacks for 'Body' field...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"   Trying selector {idx}/{len(selectors)} for 'Body' field (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"   Found 'Body' field with selector {idx}")

            try:
                print("    Clicking 'Body' field to focus...")
                sb.click(selector)
                time.sleep(_sf(0.2))
            except Exception as e:
                print(f"    Could not click 'Body' field (continuing anyway): {e}")

            body_preview = body[:50] + "..." if len(body) > 50 else body
            print(f"    Filling body ({len(body)} chars): {body_preview}")

            element = sb.find_element(selector)

            # Always clear the body first — Gmail's saved signature is
            # auto-prepended to every new compose, and we don't want our
            # body to be appended to "Warmly, Harsh Kashyap," etc.
            print("    Clearing body (Cmd+A + Delete) to remove Gmail signature...")
            _clear_body_field(sb, element)
            time.sleep(_sf(0.1))

            methods = []
            if any(s[0] != "normal" for s in _parse_formatted_segments(body)):
                methods.append(("formatted typing (bold/italic)", lambda: _type_formatted_body(sb, element, body)))
            methods.extend([
                ("innerText", lambda: _try_innertext_body(sb, element, body)),
                ("clipboard paste", lambda: _paste_body_via_clipboard(sb, body, element)),
            ])
            for method_name, try_fn in methods:
                try:
                    if try_fn():
                        print(f"   Filled 'Body' field via {method_name}")
                        return True
                except Exception as e:
                    print(f"    {method_name} failed: {e}")
            print("    Falling back to character-by-character typing...")
            for char in body:
                if char == "\n":
                    element.send_keys(Keys.RETURN)
                else:
                    element.send_keys(char)
            print("   Filled 'Body' field (character-by-character)")
            return True

        except Exception as e:
            print(f"   Selector {idx} failed: {str(e)[:50]}...")
            continue

    print("   Trying final fallback: searching all divs for 'Message Body'...")
    try:
        all_divs = sb.find_elements("div[aria-label*='Message Body']")
        for div in all_divs:
            try:
                if div.is_displayed():
                    print("    Clicking found div...")
                    div.click()
                    time.sleep(_sf(0.2))
                    body_preview = body[:50] + "..." if len(body) > 50 else body
                    print(f"    Filling body ({len(body)} chars): {body_preview}")
                    methods = []
                    if any(s[0] != "normal" for s in _parse_formatted_segments(body)):
                        methods.append(("formatted typing", lambda d=div: _type_formatted_body(sb, d, body)))
                    methods.extend([
                        ("innerText", lambda d=div: _try_innertext_body(sb, d, body)),
                        ("clipboard paste", lambda d=div: _paste_body_via_clipboard(sb, body, d)),
                    ])
                    for method_name, try_fn in methods:
                        try:
                            if try_fn():
                                print(f"   Final fallback succeeded via {method_name}")
                                return True
                        except Exception:
                            pass
                    for char in body:
                        if char == "\n":
                            div.send_keys(Keys.RETURN)
                        else:
                            div.send_keys(char)
                    print("   Final fallback succeeded (character-by-character)")
                    return True
            except Exception:
                continue
        print("   Final fallback found no usable div")
    except Exception as e:
        print(f"   Final fallback failed: {str(e)[:50]}...")

    raise Exception("Could not find or interact with 'Body' field after trying all strategies")


def find_and_click_send_button(sb) -> bool:
    print("   Looking for 'Send' button...")

    print("   Trying JavaScript method for 'Send' button...")
    try:
        js_code = """
        var buttons = document.querySelectorAll('div[role="button"]');
        for (var i = 0; i < buttons.length; i++) {
            var btn = buttons[i];
            var tooltip = btn.getAttribute('data-tooltip') || '';
            var ariaLabel = btn.getAttribute('aria-label') || '';
            if (btn.offsetParent !== null && (tooltip.toLowerCase().includes('send') || ariaLabel.toLowerCase().includes('send'))) {
                btn.click();
                return true;
            }
        }
        return false;
        """
        result = sb.execute_script(js_code)
        if result:
            print("   JavaScript method succeeded for 'Send' button")
            time.sleep(_sf(0.3))
            return True
        else:
            print("   JavaScript method found no 'Send' button")
    except Exception as e:
        print(f"   JavaScript method failed: {str(e)[:50]}...")

    selectors = [
        "div[role='button'][data-tooltip^='Send']",
        "div[role='button'][aria-label*='Send']",
        "div[role='button'][data-tooltip*='Send']",
        "div[aria-label='Send']",
        "div[role='button'][aria-label='Send']",
        "div.T-I.J-J5-Ji.aoO[role='button']",
    ]

    print("   Trying selector fallbacks for 'Send' button...")
    for idx, selector in enumerate(selectors, 1):
        try:
            print(f"   Trying selector {idx}/{len(selectors)} for 'Send' button (waiting up to 5s)...")
            sb.wait_for_element_visible(selector, timeout=5)
            print(f"   Found 'Send' button with selector {idx}")

            print("    Clicking 'Send' button...")
            sb.click(selector)
            print("   Successfully clicked 'Send' button")
            return True

        except Exception as e:
            print(f"   Selector {idx} failed: {str(e)[:50]}...")
            continue

    print("   Trying final fallback: searching all buttons for 'Send'...")
    try:
        all_buttons = sb.find_elements("div[role='button']")
        for btn in all_buttons:
            try:
                if btn.is_displayed():
                    tooltip = btn.get_attribute("data-tooltip") or ""
                    aria_label = btn.get_attribute("aria-label") or ""
                    text = btn.text or ""
                    if "send" in tooltip.lower() or "send" in aria_label.lower() or "send" in text.lower():
                        print("    Clicking found button...")
                        btn.click()
                        print("   Final fallback succeeded for 'Send' button")
                        return True
            except Exception:
                continue
        print("   Final fallback found no usable 'Send' button")
    except Exception as e:
        print(f"   Final fallback failed: {str(e)[:50]}...")

    print("   Could not find or click 'Send' button after trying all strategies")
    return False


def _click_compose_button(sb) -> bool:
    """Try all backup selectors to click the Gmail Compose button. Returns True if clicked."""
    from selenium.webdriver.common.by import By

    for selector, sel_type in COMPOSE_SELECTORS:
        try:
            by = By.XPATH if sel_type == "xpath" else By.CSS_SELECTOR
            els = sb.driver.find_elements(by, selector)
            for el in els:
                if el.is_displayed() and el.is_enabled():
                    sb.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                    time.sleep(_sf(0.3))
                    el.click()
                    return True
        except Exception:
            continue
    return False


def _resolve_resume_attachment() -> Path | None:
    """Local resume PDF to attach when RESUME_PATH exists."""
    path = getattr(p2, "RESUME_PATH", None)
    if not path:
        return None
    p = Path(path).expanduser()
    if p.is_file():
        return p.resolve()
    return None


def _attach_resume_to_compose(sb, resume_path: Path) -> bool:
    """Attach resume PDF via Gmail compose file input."""
    from selenium.webdriver.common.by import By

    path_str = str(resume_path)
    selectors = (
        "input[type='file']",
        "input[name='Filedata']",
        "input[accept*='pdf']",
    )
    for sel in selectors:
        try:
            inputs = sb.driver.find_elements(By.CSS_SELECTOR, sel)
            for inp in inputs:
                try:
                    inp.send_keys(path_str)
                    time.sleep(_sf(1.2))
                    print(f"   Attached resume: {resume_path.name}")
                    return True
                except Exception:
                    continue
        except Exception:
            continue
    print(f"   Could not attach resume (file input not found): {resume_path.name}")
    return False


def send_email_via_gmail_ui(
    sb, to_email: str, subject: str, body: str, cc_emails: list[str] | None = None
) -> bool:
    print(f"\n Starting email composition for: {to_email}" + (f" (CC: {len(cc_emails or [])} extra)" if cc_emails else ""))
    try:
        print("    Clicking Compose button...")
        clicked = _click_compose_button(sb)
        if not clicked:
            print("    All Compose selectors failed.")
            raise Exception("Could not find or click Compose button")
        print("   Compose button clicked")

        wait_time = _sf(random.uniform(1, 2))
        print(f"   Waiting {wait_time:.1f}s for compose window to open...")
        time.sleep(wait_time)

        find_and_type_to_field(sb, to_email)

        if cc_emails:
            time.sleep(_sf(0.3))
            find_and_type_cc_field(sb, cc_emails)

        delay = _sf(random.uniform(p2.FIELD_DELAY_MIN_SECONDS, p2.FIELD_DELAY_MAX_SECONDS))
        print(f"   Waiting {delay:.1f}s before filling Subject...")
        time.sleep(delay)

        find_and_type_subject_field(sb, subject)

        delay = _sf(random.uniform(p2.BEFORE_BODY_DELAY_MIN_SECONDS, p2.BEFORE_BODY_DELAY_MAX_SECONDS))
        print(f"   Waiting {delay:.1f}s before filling Body (simulating reading subject)...")
        time.sleep(delay)

        find_and_type_body_field(sb, body)

        resume_path = _resolve_resume_attachment()
        if resume_path:
            time.sleep(_sf(0.5))
            _attach_resume_to_compose(sb, resume_path)

        delay = _sf(random.uniform(p2.BEFORE_SEND_DELAY_MIN_SECONDS, p2.BEFORE_SEND_DELAY_MAX_SECONDS))
        print(f"   Waiting {delay:.1f}s before clicking Send (simulating review)...")
        time.sleep(delay)

        send_success = find_and_click_send_button(sb)

        if send_success:
            wait_time = _sf(random.uniform(1, 2))
            print(f"   Waiting {wait_time:.1f}s for Gmail action to complete...")
            time.sleep(wait_time)
            print(f"   Sent to {to_email}\n")
            return True
        else:
            print(f"   Email composition failed - Send button not clicked for: {to_email}\n")
            return False

    except Exception as e:
        print(f"   Exception during email composition: {str(e)[:100]}...\n")
        return False


def main() -> None:
    p2.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    total_emails = 0
    sent_count = 0
    failed_count = 0
    skipped_count = 0

    with open(p2.JOBS_CSV, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        jobs_fieldnames = _resolve_jobs_fieldnames(reader.fieldnames)
        all_rows = list(reader)

    repeat_allowed = _as_bool(getattr(config, "REPEAT_ALLOWED", True), default=True)
    if repeat_allowed:
        print("REPEAT_ALLOWED=True - sending all rows from job_applications.csv.")
    else:
        all_rows, removed_repeat, removed_malformed = _clean_jobs_csv_for_repeat_policy(
            all_rows, jobs_fieldnames
        )
        _write_jobs_csv(all_rows, jobs_fieldnames)
        print(
            "REPEAT_ALLOWED=False - cleaned job_applications.csv before send: "
            f"removed {removed_repeat} previously-contacted rows and "
            f"{removed_malformed} malformed rows."
        )

    total_rows = len(all_rows)
    if total_rows == 0:
        print("No eligible rows left in job_applications.csv after cleanup. Nothing to send.")
        return

    # Pre-run: create per-company contact lists under logs/companies/<company>/people.csv
    _write_company_contact_lists(all_rows)

    from seleniumbase import SB

    with SB(uc=True, headed=True) as sb:  # headed=True so you can see and handle OTP
        if not login_gmail(sb):
            print("Stopping because Gmail login did not succeed.")
            time.sleep(_sf(5))
            return

        open_gmail_inbox(sb)

        for i, row in enumerate(all_rows):
                # If a CSV row has more columns than headers (often caused by unquoted commas),
                # DictReader stores extras under the None key. Skip those rows to avoid mis-sends.
                if None in row and row[None]:
                    skipped_count += 1
                    print(
                        f"  Skipped row due to CSV column mismatch (likely an unquoted comma in a field) {i + 1}/{total_rows}. "
                        "Wrap comma-containing fields in double quotes."
                    )
                    with open(p2.PENDING_LOG, "a") as f:
                        f.write("csv_column_mismatch - extra columns detected (check quoting)\n")
                    continue

                name = (_safe_get(row, "name") or "").strip()
                emails_raw = (_safe_get(row, "email") or "").strip()
                emails = _split_emails(emails_raw)
                total_emails += 1

                if not emails:
                    skipped_count += 1
                    print(f"  Skipped: {name or 'Unknown'} - email missing {i + 1}/{total_rows}")
                    with open(p2.PENDING_LOG, "a") as f:
                        f.write(f"{name or 'Unknown'} - email missing\n")
                    continue

                try:
                    # Validate multi-role vs multi-job_id counts to prevent wrong mapping.
                    roles = _split_roles(_safe_get(row, "role"))
                    job_ids = _split_multi(_safe_get(row, "job_id"))

                    if len(roles) > 1:
                        # Allowed:
                        # - 0 job_ids (no ids)
                        # - 1 job_id (applies to all roles)
                        # - N job_ids matching N roles
                        if job_ids and len(job_ids) not in (1, len(roles)):
                            skipped_count += 1
                            print(
                                f"  Skipped: {name or 'Unknown'} ({emails[0]}) {i + 1}/{total_rows} - "
                                f"job_id count ({len(job_ids)}) doesn't match role count ({len(roles)})."
                            )
                            with open(p2.PENDING_LOG, "a") as f:
                                f.write(
                                    f"{name},{emails_raw},job_id_count_mismatch roles={len(roles)} job_ids={len(job_ids)}\n"
                                )
                            continue

                    if i > 0:
                        break_interval = random.randint(p2.BREAK_AFTER_EMAILS_MIN, p2.BREAK_AFTER_EMAILS_MAX)
                        if i % break_interval == 0:
                            break_duration = _sf(random.uniform(
                                p2.BREAK_DURATION_MIN_SECONDS, p2.BREAK_DURATION_MAX_SECONDS
                            ))
                            print(f"  Taking a {break_duration:.1f}s break after {i} emails...")
                            time.sleep(break_duration)

                            if random.random() < p2.INBOX_SCROLL_PROBABILITY:
                                scroll_inbox(sb)

                    subject, body = build_email(row, i)
                    # Multi-email strategy: "cc_remaining" = To=first, CC=rest (one send); "first_success" = try each until one sends
                    strategy = getattr(config, "MULTI_EMAIL_STRATEGY", "first_success")
                    send_success = False
                    email_used = None
                    if len(emails) > 1 and strategy == "cc_remaining":
                        to_email = emails[0]
                        cc_emails = emails[1:]
                        send_success = send_email_via_gmail_ui(sb, to_email, subject, body, cc_emails=cc_emails)
                        email_used = to_email
                    else:
                        for candidate_email in emails:
                            send_success = send_email_via_gmail_ui(sb, candidate_email, subject, body)
                            if send_success:
                                email_used = candidate_email
                                break
                            if len(emails) > 1:
                                print(f"    {candidate_email} failed, trying next guess...")

                    if send_success:
                        sent_count += 1
                        print(f" Sent via Gmail UI: {name or 'Unknown'} ({email_used}) {i + 1}/{total_rows} running")

                        with open(p2.SENT_LOG, "a") as f:
                            comp = (_safe_get(row, "company") or "Unknown").strip()
                            role = (_safe_get(row, "role") or "Unknown").strip()
                            job_id = (_safe_get(row, "job_id") or "").strip()
                            f.write(f"{name},{email_used},{comp},{role},{job_id}\n")
                    else:
                        failed_count += 1
                        attempted = ", ".join(emails)
                        print(f" Failed via Gmail UI: {name} ({attempted}) {i + 1}/{total_rows} running - all guesses failed")
                        with open(p2.PENDING_LOG, "a") as f:
                            f.write(f"{name},{attempted},send_button_failed\n")

                    delay = _sf(random.uniform(p2.SEND_DELAY_MIN_SECONDS, p2.SEND_DELAY_MAX_SECONDS))
                    time.sleep(delay)

                    if random.random() < p2.INBOX_SCROLL_PROBABILITY:
                        scroll_inbox(sb)

                except Exception as e:
                    failed_count += 1
                    attempted = ", ".join(emails)
                    print(f" Failed via Gmail UI: {name} ({attempted}) {i + 1}/{total_rows} running - {e}")
                    with open(p2.PENDING_LOG, "a") as f:
                        f.write(f"{name},{attempted},error: {str(e)}\n")

    print("\n" + "=" * 60)
    print(" FINAL SUMMARY")
    print("=" * 60)
    print(f"Total emails processed: {total_emails}")
    print(f" Successfully sent: {sent_count}")
    print(f" Failed: {failed_count}")
    print(f"  Skipped (invalid email): {skipped_count}")
    print("=" * 60)

    with open(p2.SUMMARY_LOG, "a") as f:
        f.write(f"\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total: {total_emails} | Sent: {sent_count} | Failed: {failed_count} | Skipped: {skipped_count}\n")

    time.sleep(_sf(5))


def _linkedin_find_message_buttons(sb):
    """Find visible 'Message' buttons on the current LinkedIn people search page. Returns list of WebElements."""
    from selenium.webdriver.common.by import By

    buttons = []

    def add_candidates(candidates):
        for el in candidates:
            try:
                if el and el.is_displayed() and el.is_enabled() and el not in buttons:
                    aria = (el.get_attribute("aria-label") or "")
                    raw_text = (el.text or "").strip()
                    if "Connect" in aria or "Connect" == raw_text:
                        continue
                    if "Pending" in aria or "Pending" in raw_text:
                        continue
                    if "Following" in aria or "Follow" == raw_text:
                        continue
                    buttons.append(el)
            except Exception:
                continue

    # 1) User-provided XPath: //*[@id="workspace"]/div/div/div/div[1]/div/div/div/div[2]/div[1]/div[1]/a/div/div[1]/div[2]/div/div/div/div/a/span
    try:
        span = sb.driver.find_element(By.XPATH, "//*[@id='workspace']/div/div/div/div[1]/div/div/div/div[2]/div[1]/div[1]/a/div/div[1]/div[2]/div/div/div/div/a/span")
        if span.is_displayed() and "Message" in (span.text or ""):
            try:
                parent = span.find_element(By.XPATH, "./ancestor::a[1]")
                if parent and parent.is_displayed() and parent.is_enabled() and parent not in buttons:
                    buttons.append(parent)
            except Exception:
                # Try clicking span directly
                if span not in buttons:
                    buttons.append(span)
    except Exception:
        pass
    if buttons:
        return buttons

    # 2) Span with class containing "Message" text (user-provided structure)
    try:
        spans = sb.driver.find_elements(By.XPATH, "//span[contains(@class, '_8a93adcc') or contains(@class, 'ea15eb81')]")
        for sp in spans:
            if sp.is_displayed() and "Message" in (sp.text or ""):
                try:
                    parent = sp.find_element(By.XPATH, "./ancestor::a[1] | ./ancestor::button[1]")
                    if parent and parent.is_displayed() and parent.is_enabled() and parent not in buttons:
                        buttons.append(parent)
                except Exception:
                    if sp not in buttons:
                        buttons.append(sp)
    except Exception:
        pass
    if buttons:
        return buttons

    # 2b) New user-provided span: _0d6cdbe3, _6dafcce0, inner span b7af5f5b with "Message"
    try:
        spans = sb.driver.find_elements(By.XPATH, "//span[contains(@class, '_0d6cdbe3') or contains(@class, '_6dafcce0') or contains(@class, 'b7af5f5b')]")
        for sp in spans:
            if sp.is_displayed() and "Message" in (sp.text or ""):
                try:
                    parent = sp.find_element(By.XPATH, "./ancestor::a[1] | ./ancestor::button[1]")
                    if parent and parent.is_displayed() and parent.is_enabled() and parent not in buttons:
                        buttons.append(parent)
                except Exception:
                    if sp not in buttons:
                        buttons.append(sp)
    except Exception:
        pass
    if buttons:
        return buttons

    # 3) aria-label contains "Message"
    try:
        candidates = sb.driver.find_elements(By.CSS_SELECTOR, "[aria-label*='Message']")
        add_candidates(candidates)
    except Exception:
        pass
    if buttons:
        return buttons

    # 4) Button or link with text "Message"
    try:
        candidates = sb.driver.find_elements(By.XPATH, "//button[contains(normalize-space(.), 'Message')] | //a[contains(normalize-space(.), 'Message')]")
        add_candidates(candidates)
    except Exception:
        pass
    if buttons:
        return buttons

    # 5) Span with text "Message" → click parent
    try:
        spans = sb.driver.find_elements(By.XPATH, "//span[normalize-space(.)='Message']")
        for sp in spans:
            if not sp.is_displayed():
                continue
            try:
                parent = sp.find_element(By.XPATH, "./ancestor::button[1] | ./ancestor::a[1]")
                if parent and parent.is_displayed() and parent.is_enabled() and parent not in buttons:
                    buttons.append(parent)
            except Exception:
                pass
    except Exception:
        pass

    # 6) Any span containing "Message" text, get clickable ancestor
    try:
        spans = sb.driver.find_elements(By.XPATH, "//span[contains(normalize-space(.), 'Message')]")
        for sp in spans:
            if not sp.is_displayed():
                continue
            try:
                # Try parent link or button
                parent = sp.find_element(By.XPATH, "./ancestor::a[1] | ./ancestor::button[1] | ./ancestor::div[@role='button'][1]")
                if parent and parent.is_displayed() and parent.is_enabled() and parent not in buttons:
                    buttons.append(parent)
            except Exception:
                pass
    except Exception:
        pass

    return buttons


def _linkedin_type_and_send_message(sb, message: str) -> bool:
    """Type message in LinkedIn message composer and send it. Returns True if sent successfully."""
    try:
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC

        # Wait for message panel to open (random delay for anti-ban)
        _linkedin_sleep(getattr(p2, "LINKEDIN_MESSAGE_DELAY_MIN", 5), getattr(p2, "LINKEDIN_MESSAGE_DELAY_MAX", 14))
        try:
            WebDriverWait(sb.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[contenteditable='true'], textarea, div.msg-form__contenteditable, [role='textbox']"))
            )
        except Exception:
            pass

        def try_send_button():
            """Try multiple ways to find and click the Send button. Returns True if clicked."""
            send_selectors = [
                ("CSS", "button[aria-label*='Send']"),
                ("CSS", "button[aria-label*='send']"),
                ("CSS", "[aria-label*='Send']"),
                ("CSS", "button[data-control-name='send']"),
                ("CSS", "button.msg-form__send-button"),
                ("CSS", ".msg-form__send-button"),
                ("XPATH", "//button[.//span[contains(text(), 'Send')]]"),
                ("XPATH", "//button[contains(@aria-label, 'Send')]"),
                ("XPATH", "//*[@role='button' and contains(., 'Send')]"),
                ("XPATH", "//span[text()='Send']/ancestor::button[1]"),
                ("XPATH", "//button[.//*[local-name()='svg']]"),  # Icon button (send arrow)
                ("CSS", "button[type='submit']"),
                ("XPATH", "//form[contains(@class, 'msg-form')]//button[@type='submit']"),
                ("XPATH", "//button[.//svg[@id='send-privately-small']]"),
                ("XPATH", "//button[.//*[name()='svg' and .//*[name()='path']]]"),
            ]
            for kind, sel in send_selectors:
                try:
                    if kind == "CSS":
                        els = sb.driver.find_elements(By.CSS_SELECTOR, sel)
                    else:
                        els = sb.driver.find_elements(By.XPATH, sel)
                    for btn in els:
                        if not btn.is_displayed() or not btn.is_enabled():
                            continue
                        # Prefer buttons that look like Send (small, in message area)
                        try:
                            sb.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                            time.sleep(_sf(0.2))
                            sb.driver.execute_script("arguments[0].click();", btn)
                            time.sleep(_sf(2))
                            return True
                        except Exception:
                            try:
                                btn.click()
                                time.sleep(_sf(2))
                                return True
                            except Exception:
                                pass
                except Exception:
                    continue
            return False

        def type_into_composer(ta):
            ta.click()
            time.sleep(_sf(0.5))
            try:
                sb.driver.execute_script("arguments[0].innerHTML = ''; arguments[0].focus();", ta)
            except Exception:
                pass
            time.sleep(_sf(0.3))
            try:
                ta.send_keys(message)
            except Exception:
                # Fallback: paste via JS for contenteditable
                escaped = message.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
                sb.driver.execute_script(
                    "arguments[0].innerText = arguments[1]; arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
                    ta, message
                )
            time.sleep(_sf(1))

        # Find message composer - multiple approaches
        composer_selectors = [
            "div.msg-form__contenteditable",
            "div[contenteditable='true'][aria-label*='message']",
            "div[contenteditable='true'][aria-label*='Message']",
            "div[contenteditable='true'][data-placeholder*='message']",
            "div[contenteditable='true'][data-placeholder*='Write']",
            "div[contenteditable='true'][placeholder*='message']",
            "div[contenteditable='true'][placeholder*='Write']",
            "div[contenteditable='true']",
            "textarea[placeholder*='message']",
            "textarea[placeholder*='Message']",
            "textarea[placeholder*='Write']",
            "div[role='textbox']",
            "p[data-placeholder*='message']",
            "p[data-placeholder*='Write']",
        ]
        for selector in composer_selectors:
            try:
                textareas = sb.driver.find_elements(By.CSS_SELECTOR, selector)
                for ta in textareas:
                    if not ta.is_displayed():
                        continue
                    try:
                        type_into_composer(ta)
                        if try_send_button():
                            return True
                    except Exception:
                        continue
            except Exception:
                continue

        # XPath fallbacks for contenteditable
        for xpath in [
            "//div[@contenteditable='true']",
            "//div[contains(@class, 'msg-form')]//div[@contenteditable='true']",
            "//div[contains(@class, 'contenteditable')]",
        ]:
            try:
                for ta in sb.driver.find_elements(By.XPATH, xpath):
                    if not ta.is_displayed():
                        continue
                    try:
                        type_into_composer(ta)
                        if try_send_button():
                            return True
                    except Exception:
                        continue
            except Exception:
                continue

        # Fallback: try Send button only (composer might already have focus)
        if try_send_button():
            return True
    except Exception:
        pass
    return False


def send_linkedin_messages(sb, position: str, company: str, pages: int) -> dict:
    """
    Log in to LinkedIn, search for \"{position} {company}\", filter to 1st degree connections,
    and send messages for up to `pages` pages.
    Returns dict with sent_count, skipped_count, failed_count.
    """
    if not login_linkedin(sb):
        return {"sent_count": 0, "skipped_count": 0, "failed_count": 0}

    query = f"{position} {company}".strip()
    if not query:
        print("Position and company cannot both be empty.")
        return {"sent_count": 0, "skipped_count": 0, "failed_count": 0}

    # Build message from email template (remove greeting line, prepend "Hey, looking for...")
    templates = _job_templates_for_company(company)
    template = templates[0] if templates else {"body": ""}
    body_template = template.get("body", "")
    # Remove greeting line (Dear/Hello {first_name},)
    body_template = re.sub(r"^(Dear|Hello)\s*\{first_name\},?\s*\n?", "", body_template, flags=re.IGNORECASE | re.MULTILINE)
    # Format with company and position
    message_body = body_template.format(
        first_name="",  # Not used
        company=company,
        role=position,
        role_display=position,
        resume_link=p2.RESUME_LINK or "",
        job_id="",
        job_ids="",
    )
    # Prepend "Hey, looking for {position} at {company}"
    message = f"Hey, looking for {position} at {company}\n\n{message_body.strip()}"

    encoded = quote_plus(query)
    search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded}"
    print(f"Opening people search: {query!r}")
    sb.uc_open(search_url)
    _linkedin_sleep(getattr(p2, "LINKEDIN_SEARCH_WAIT_MIN", 8), getattr(p2, "LINKEDIN_SEARCH_WAIT_MAX", 18))

    # Filter to 1st degree connections
    try:
        from selenium.webdriver.common.by import By
        people_btn = sb.driver.find_elements(By.XPATH, "//button[.//span[text()='People']]")
        if people_btn and people_btn[0].is_displayed():
            people_btn[0].click()
            _linkedin_sleep(1.5, 3.5)
        try:
            label = sb.driver.find_element(By.XPATH, "/html/body/div/div[2]/div[2]/div[2]/div/div/div/div/div/div/div[2]/div[1]/div/label")
            if label.is_displayed() and "1st" in (label.text or ""):
                label.click()
                _linkedin_sleep(1.5, 3.0)
                print("   Selected 1st degree filter via XPath")
        except Exception:
            pass
        try:
            labels = sb.driver.find_elements(By.XPATH, "//label[contains(@class, '_3eded4ad') and contains(normalize-space(.), '1st')]")
            for lbl in labels:
                if lbl.is_displayed():
                    lbl.click()
                    _linkedin_sleep(1.5, 3.0)
                    print("   Selected 1st degree filter via class _3eded4ad")
                    break
        except Exception:
            pass
        try:
            labels = sb.driver.find_elements(By.XPATH, "//label[contains(@class, 'dedaf99f') and contains(text(), '1st')]")
            for lbl in labels:
                if lbl.is_displayed() and "1st" in (lbl.text or ""):
                    lbl.click()
                    _linkedin_sleep(1.5, 3.0)
                    print("   Selected 1st degree filter via class dedaf99f")
                    break
        except Exception:
            pass
        try:
            labels = sb.driver.find_elements(By.XPATH, "//label[normalize-space(.)='1st']")
            for lbl in labels:
                if lbl.is_displayed():
                    lbl.click()
                    _linkedin_sleep(1.5, 3.0)
                    print("   Selected 1st degree filter via label text")
                    break
        except Exception:
            pass
        for filter_text in ["1st", "1st degree", "1st connections"]:
            try:
                filter_btn = sb.driver.find_elements(By.XPATH, f"//button[.//span[contains(text(), '{filter_text}')]]")
                if filter_btn and filter_btn[0].is_displayed():
                    filter_btn[0].click()
                    _linkedin_sleep(1.5, 3.0)
                    print(f"   Selected 1st degree filter via button: {filter_text}")
                    break
            except Exception:
                continue
        try:
            all_filters = sb.driver.find_elements(By.XPATH, "//button[contains(text(), 'All filters')]")
            if all_filters:
                all_filters[0].click()
                _linkedin_sleep(0.8, 2.0)
                connections = sb.driver.find_elements(By.XPATH, "//label[contains(text(), '1st')]")
                if connections:
                    connections[0].click()
                    _linkedin_sleep(0.8, 2.0)
                    apply_btn = sb.driver.find_elements(By.XPATH, "//button[contains(text(), 'Show results')]")
                    if apply_btn:
                        apply_btn[0].click()
                        _linkedin_sleep(1.5, 3.5)
                        print("   Selected 1st degree filter via All Filters")
        except Exception:
            pass
    except Exception:
        pass

    sent_count = 0
    skipped_count = 0
    failed_count = 0

    for page_num in range(pages):
        print(f"\n--- Page {page_num + 1}/{pages} ---")
        _linkedin_sleep(getattr(p2, "LINKEDIN_PAGE_BEFORE_SCROLL_MIN", 1.5), getattr(p2, "LINKEDIN_PAGE_BEFORE_SCROLL_MAX", 4.0))
        try:
            sb.driver.execute_script("window.scrollTo(0, document.body.scrollHeight / 2);")
            _linkedin_sleep(getattr(p2, "LINKEDIN_SCROLL_PAUSE_MIN", 0.8), getattr(p2, "LINKEDIN_SCROLL_PAUSE_MAX", 2.5))
            sb.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            _linkedin_sleep(getattr(p2, "LINKEDIN_SCROLL_PAUSE_MIN", 0.8), getattr(p2, "LINKEDIN_SCROLL_PAUSE_MAX", 2.5))
            sb.driver.execute_script("window.scrollTo(0, 0);")
            _linkedin_sleep(getattr(p2, "LINKEDIN_SCROLL_PAUSE_MIN", 0.8), getattr(p2, "LINKEDIN_SCROLL_PAUSE_MAX", 2.5))
        except Exception:
            pass

        messages_this_page = 0
        max_per_page = p2.LINKEDIN_MAX_CONNECTIONS_PER_PAGE  # Reuse same cap
        while messages_this_page < max_per_page:
            message_buttons = _linkedin_find_message_buttons(sb)
            if not message_buttons:
                if messages_this_page == 0:
                    print("  No 'Message' buttons found on this page.")
                break
            try:
                btn = message_buttons[0]
                # Hide overlay
                try:
                    sb.driver.execute_script("""
                        var overlay = document.getElementById('interop-outlet');
                        if (overlay) overlay.style.display = 'none';
                    """)
                except Exception:
                    pass
                sb.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
                _linkedin_sleep(getattr(p2, "LINKEDIN_BEFORE_CLICK_MIN", 0.3), getattr(p2, "LINKEDIN_BEFORE_CLICK_MAX", 1.2))
                from selenium.webdriver.common.by import By
                tag_name = btn.tag_name.lower()
                if tag_name == "span":
                    try:
                        parent = btn.find_element(By.XPATH, "./ancestor::a[1] | ./ancestor::button[1] | ./ancestor::div[@role='button'][1]")
                        if parent and parent.is_displayed() and parent.is_enabled():
                            try:
                                sb.driver.execute_script("arguments[0].click();", parent)
                                _linkedin_sleep(getattr(p2, "LINKEDIN_MESSAGE_DELAY_MIN", 5), getattr(p2, "LINKEDIN_MESSAGE_DELAY_MAX", 14))
                                if _linkedin_type_and_send_message(sb, message):
                                    sent_count += 1
                                    messages_this_page += 1
                                    print(f"   Message sent ({sent_count} total)")
                                else:
                                    failed_count += 1
                                    print(f"   Failed to send message")
                                _linkedin_sleep(p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS, p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS)
                                continue
                            except Exception:
                                pass
                    except Exception:
                        pass
                try:
                    sb.driver.execute_script("arguments[0].click();", btn)
                except Exception:
                    try:
                        btn.click()
                    except Exception:
                        sb.driver.execute_script("""
                            var rect = arguments[0].getBoundingClientRect();
                            var x = rect.left + rect.width / 2;
                            var y = rect.top + rect.height / 2;
                            var evt = new MouseEvent('click', {view: window, bubbles: true, cancelable: true, clientX: x, clientY: y});
                            arguments[0].dispatchEvent(evt);
                        """, btn)
                _linkedin_sleep(getattr(p2, "LINKEDIN_MESSAGE_DELAY_MIN", 5), getattr(p2, "LINKEDIN_MESSAGE_DELAY_MAX", 14))
                if _linkedin_type_and_send_message(sb, message):
                    sent_count += 1
                    messages_this_page += 1
                    print(f"   Message sent ({sent_count} total)")
                else:
                    failed_count += 1
                    print(f"   Failed to send message")
            except Exception as e:
                failed_count += 1
                print(f"   Failed to click Message: {e}")
            _linkedin_sleep(p2.LINKEDIN_CONNECTION_DELAY_MIN_SECONDS, p2.LINKEDIN_CONNECTION_DELAY_MAX_SECONDS)

        if page_num < pages - 1:
            try:
                from selenium.webdriver.common.by import By
                next_btn = sb.driver.find_elements(By.CSS_SELECTOR, "button[aria-label='Next']")
                if not next_btn:
                    next_btn = sb.driver.find_elements(By.XPATH, "//button[.//span[text()='Next']]")
                if next_btn and next_btn[0].is_displayed():
                    next_btn[0].click()
                    _linkedin_sleep(getattr(p2, "LINKEDIN_NEXT_PAGE_WAIT_MIN", 3), getattr(p2, "LINKEDIN_NEXT_PAGE_WAIT_MAX", 7))
                else:
                    print("  No 'Next' button; stopping pagination.")
                    break
            except Exception as e:
                print(f"  Could not go to next page: {e}")
                break

    return {"sent_count": sent_count, "skipped_count": skipped_count, "failed_count": failed_count}


def main_linkedin_messages(position: str, company: str, pages: int) -> None:
    """Run LinkedIn login, search for position+company, filter 1st degree, and send messages for up to `pages` pages."""
    from seleniumbase import SB

    p2.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    with SB(uc=True, headed=True) as sb:
        stats = send_linkedin_messages(sb, position=position, company=company, pages=pages)

    print("\n" + "=" * 60)
    print(" LINKEDIN MESSAGES SUMMARY")
    print("=" * 60)
    print(f" Messages sent: {stats['sent_count']}")
    print(f" Failed: {stats['failed_count']}")
    print("=" * 60)
    time.sleep(_sf(5))


def _parse_linkedin_connection_entries() -> list[tuple[str, str, int]]:
    """
    Read config LINKEDIN_POSITION, LINKEDIN_COMPANY, LINKEDIN_PAGES (lists).
    Pair by index: (position[i], company[i], pages[i]). If pages is shorter, use last value or 1.
    """
    positions = list(config.LINKEDIN_POSITION) if getattr(config, "LINKEDIN_POSITION", None) else []
    companies = list(config.LINKEDIN_COMPANY) if getattr(config, "LINKEDIN_COMPANY", None) else []
    pages_list = list(config.LINKEDIN_PAGES) if getattr(config, "LINKEDIN_PAGES", None) else []

    # Normalize to lists of strings / ints
    positions = [str(p).strip() for p in positions if str(p).strip()]
    companies = [str(c).strip() for c in companies if str(c).strip()]
    pages_list = [max(1, int(p)) for p in pages_list] if pages_list else [1]

    n = max(len(positions), len(companies))
    if n == 0:
        return []

    # Pair by index; if one list is shorter, repeat its last element (or use default)
    if len(positions) < n:
        positions.extend([positions[-1] if positions else ""] * (n - len(positions)))
    if len(companies) < n:
        companies.extend([companies[-1] if companies else ""] * (n - len(companies)))
    if len(pages_list) < n:
        pages_list.extend([pages_list[-1]] * (n - len(pages_list)))

    return [(positions[i], companies[i], pages_list[i]) for i in range(n)]


def _run_linkedin_connections_with_session(
    sb, extract_names: bool = False, send_requests: bool = True
) -> dict:
    """
    Core runner that assumes an existing SeleniumBase session.
    Logs in to LinkedIn if needed, then iterates over config entries.
    Returns dict with total_sent and total_failed.
    """
    entries = _parse_linkedin_connection_entries()
    if not entries:
        print("No LINKEDIN_POSITION / LINKEDIN_COMPANY / LINKEDIN_PAGES entries in config.")
        return {"total_sent": 0, "total_failed": 0}

    print(f"📋 Will run connection requests for {len(entries)} search(es):")
    for i, (pos, co, pg) in enumerate(entries, 1):
        print(f"   {i}. {pos!r} at {co!r} - {pg} page(s)")

    total_sent = 0
    total_failed = 0

    # Login if not already on a LinkedIn authenticated page
    try:
        current_url = sb.get_current_url()
        if (
            "linkedin.com/feed" in current_url
            or "linkedin.com/in/" in current_url
            or "linkedin.com/mynetwork" in current_url
        ):
            print(" Already on a LinkedIn page, continuing with existing session (if authenticated).")
        else:
            if not login_linkedin(sb):
                print("Stopping because LinkedIn login did not succeed.")
                time.sleep(_sf(5))
                return {"total_sent": 0, "total_failed": 0}
    except Exception:
        # Browser might not have a URL yet, need to login
        if not login_linkedin(sb):
            print("Stopping because LinkedIn login did not succeed.")
            time.sleep(_sf(5))
            return {"total_sent": 0, "total_failed": 0}

    for idx, (position, company, pages) in enumerate(entries, 1):
        if idx > 1:
            break_sec = _sf(random.uniform(
                getattr(p2, "LINKEDIN_BETWEEN_SEARCHES_MIN", 15),
                getattr(p2, "LINKEDIN_BETWEEN_SEARCHES_MAX", 45),
            ))
            print(f"\n  Break between searches: {break_sec:.1f}s (anti-ban)...")
            time.sleep(break_sec)
        print(
            f"\n{'='*60}\n[{idx}/{len(entries)}] Position: {position!r} | Company: {company!r} | Pages: {pages}\n{'='*60}"
        )

        # Collect per-connection name info for this specific (position, company) entry
        name_rows: list[tuple[str, str, str]] = []

        stats = _linkedin_run_connection_search(
            sb,
            position=position,
            company=company,
            pages=pages,
            log_rows=name_rows if extract_names else None,
            send_requests=send_requests,
        )
        total_sent += stats["sent_count"]
        total_failed += stats["failed_count"]

        # Persist extracted names under logs/companies/<company>/position_{idx}.csv
        if extract_names:
            if name_rows:
                import csv
                import re

                safe_company = re.sub(
                    r"[^\w\-]+", "_", (company or "unknown_company").strip()
                ) or "unknown_company"
                dir_path = p2.company_log_dir(safe_company)
                dir_path.mkdir(parents=True, exist_ok=True)

                file_path = dir_path / f"position_{idx}.csv"
                with open(file_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["S.no", "First Name", "Last Name", "Position"])
                    for row_num, (pos_value, first_name, last_name) in enumerate(
                        name_rows, 1
                    ):
                        writer.writerow([row_num, first_name, last_name, pos_value])
                print(
                    f"Saved LinkedIn names log for {position!r} at {company!r} to: {file_path}"
                )
            else:
                print(
                    f"No connection names to log for {position!r} at {company!r} (no matches or no buttons)."
                )

    return {"total_sent": total_sent, "total_failed": total_failed}


def main_linkedin_connections(extract_names: bool = False, send_requests: bool = True) -> None:
    """
    Top-level entry for LinkedIn connections.
    Creates its own SeleniumBase session and runs connection workflow once.
    """
    from seleniumbase import SB

    p2.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    with SB(uc=True, headed=True) as sb:
        stats = _run_linkedin_connections_with_session(
            sb, extract_names=extract_names, send_requests=send_requests
        )

    print("\n" + "=" * 60)
    print(" LINKEDIN CONNECTIONS SUMMARY (all searches)")
    print("=" * 60)
    print(f" Connection requests sent: {stats['total_sent']}")
    print(f" Failed: {stats['total_failed']}")
    print("=" * 60)

    time.sleep(_sf(5))


def main_linkedin_extract_and_connect() -> None:
    """
    Run both extract-names (without sending) and linkedin-connections (with sending) in a single browser session.
    This avoids requiring 2FA twice.
    """
    from seleniumbase import SB

    p2.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print(" Running LinkedIn operations in single session")
    print("=" * 60)
    print("Step 1: Extract names only (no connection requests)")
    print("Step 2: Send connection requests")
    print("=" * 60 + "\n")

    with SB(uc=True, headed=True) as sb:
        # Step 1: Extract names only
        print("\n" + "=" * 60)
        print("STEP 1: EXTRACT NAMES ONLY")
        print("=" * 60)
        _run_linkedin_connections_with_session(
            sb, extract_names=True, send_requests=False
        )

        # Small break between operations
        print("\n" + "=" * 60)
        print("  Break between operations (5 seconds)...")
        print("=" * 60)
        time.sleep(_sf(5))

        # Step 2: Send connection requests (with name extraction too)
        print("\n" + "=" * 60)
        print("STEP 2: SEND CONNECTION REQUESTS")
        print("=" * 60)
        _run_linkedin_connections_with_session(
            sb, extract_names=True, send_requests=True
        )

    print("\n" + "=" * 60)
    print(" All operations completed in single session")
    print("=" * 60)
    time.sleep(_sf(5))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gmail UI automation sender (jobs-only).")
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Print how each template renders for the first N CSV rows (no browser).",
    )
    parser.add_argument(
        "--rows",
        type=int,
        default=1,
        help="How many rows from job_applications.csv to preview (default: 1).",
    )
    parser.add_argument(
        "--linkedin-connections",
        action="store_true",
        help="Connection requests: LINKEDIN_POSITION/COMPANY/PAGES in config/settings.py.",
    )
    parser.add_argument(
        "--extract-names",
        action="store_true",
        help="Extract names from LinkedIn search results. Use alone for extract-only, or with --linkedin-connections to extract and send.",
    )
    parser.add_argument(
        "--linkedin-messages",
        action="store_true",
        help="Message 1st-degree connections: lists in config/settings.py.",
    )

    args = parser.parse_args()

    if args.linkedin_messages:
        entries = _parse_linkedin_connection_entries()
        if not entries:
            print("No LINKEDIN_POSITION / LINKEDIN_COMPANY / LINKEDIN_PAGES entries in config.")
        else:
            position, company, pages = entries[0]
            main_linkedin_messages(position=position, company=company, pages=pages)
    elif args.linkedin_connections and args.extract_names:
        # Both flags: run extract first, then send connections, all in one session
        main_linkedin_extract_and_connect()
    elif args.linkedin_connections:
        # Send connections only (with optional name extraction)
        main_linkedin_connections(extract_names=args.extract_names, send_requests=True)
    elif args.extract_names:
        # Extract-only mode: log names but do NOT send connection requests
        main_linkedin_connections(extract_names=True, send_requests=False)
    elif args.preview:
        preview_templates(rows=args.rows)
    else:
        main()
