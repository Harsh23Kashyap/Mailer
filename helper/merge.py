from __future__ import annotations

"""
Helper script to merge per-company LinkedIn name logs into a single sheet inside the same logs folder.

Usage (from `Mailer/` directory):

    # Produces/updates: logs/<CompanySlug>/jobs.csv
    # Then deletes:     logs/<CompanySlug>/position_*.csv
    python3 helper/merge.py Mistral_AI logs/Mistral_AI

    # Optional: clean rebuild (ignore existing logs/<CompanySlug>/jobs.csv)
    python3 helper/merge.py Mistral_AI logs/Mistral_AI --clean

Arguments:
    company_slug: Short company label, e.g. "Mistral_AI" (used to derive company name and email domain).
    logs_dir:     Directory that contains `position_*.csv` files produced by the LinkedIn extractor.

Behavior:
    - Reads all `position_*.csv` in logs_dir. Each file is expected to have:
        S.no, First Name, Last Name, Position
    - Produces rows for `logs_dir/jobs.csv` with columns:
        name, email, company, role, job_id
      where:
        - name   = "FirstName LastName"
        - email  = guessed as first.last@<domain>
        - company= derived from company_slug (underscores -> spaces)
        - role   = ""  (ignored as requested)
        - job_id = ""  (ignored as requested)
    - Guesses email domain as:
        <normalized_company>.com
      where normalized_company = lowercase alnum-only version of company, e.g. "Mistral AI" -> "mistralai.com".
      (You can edit `guess_domain_for_company` below if you need special-casing like "booking.com".)
    - By default, `logs_dir/jobs.csv` is appended + de-duped (keeps accumulating cleanly).
    - If you pass `--clean`, it rebuilds `logs_dir/jobs.csv` from ONLY the provided logs_dir (clean slate).
    - After a successful merge, deletes all `position_*.csv` in `logs_dir` (since they're merged).
"""

import csv
import re
import sys
from pathlib import Path
from typing import Iterable

JOBS_HEADER = ["name", "email", "company", "role", "job_id"]


def guess_domain_for_company(company_name: str) -> str:
    """
    Derive a reasonable email domain from a company name.

    Example:
        "Mistral AI" -> "mistralai.com"

    NOTE: If you want a fixed domain like "booking.com", just
    replace the body of this function with:

        return "booking.com"
    """
    base = re.sub(r"[^a-z0-9]+", "", company_name.lower())
    return f"{base}.com" if base else "example.com"


def guess_email(first_name: str, last_name: str, domain: str) -> str:
    """
    Guess an email address from first/last name using the most common pattern:

        first.last@domain

    (The prompt suggested additional rare patterns like firstinitiallast and firstlast;
    you can extend this function later if you want multiple candidates.)
    """
    first = (first_name or "").strip().lower()
    last = (last_name or "").strip().lower()

    if not first and not last:
        return f"unknown@{domain}"
    if first and not last:
        local = first
    elif not first and last:
        local = last
    else:
        local = f"{first}.{last}"
    local = re.sub(r"[^a-z0-9._]+", "", local)
    return f"{local}@{domain}"


def read_existing_jobs(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []

    rows: list[dict[str, str]] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        # If header is missing or mismatched, just ignore existing content.
        if reader.fieldnames is None:
            return []
        for row in reader:
            # Normalize keys to our schema
            norm = {key: (row.get(key, "") or "").strip() for key in JOBS_HEADER}
            rows.append(norm)
    return rows


def read_log_rows(logs_dir: Path, company_name: str, domain: str) -> list[dict[str, str]]:
    """
    Read all position_*.csv files and convert to jobs.csv-style rows.
    """
    results: list[dict[str, str]] = []

    for csv_path in sorted(logs_dir.glob("position_*.csv")):
        with csv_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            # Expect at least First Name, Last Name, Position
            for row in reader:
                first = (row.get("First Name") or "").strip()
                last = (row.get("Last Name") or "").strip()
                # Position is currently ignored for role (per request), but we could
                # wire it later if desired.
                # position = (row.get("Position") or "").strip()

                if not first and not last:
                    continue

                full_name = (first + " " + last).strip()
                email = guess_email(first, last, domain)

                results.append(
                    {
                        "name": full_name,
                        "email": email,
                        "company": company_name,
                        "role": "",
                        "job_id": "",
                    }
                )

    return results


def dedupe_rows(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    """
    Remove exact duplicates based on all key fields.
    """
    seen: set[tuple[str, str, str, str, str]] = set()
    out: list[dict[str, str]] = []

    for row in rows:
        key = (
            (row.get("name") or "").strip(),
            (row.get("email") or "").strip(),
            (row.get("company") or "").strip(),
            (row.get("role") or "").strip(),
            (row.get("job_id") or "").strip(),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "name": key[0],
                "email": key[1],
                "company": key[2],
                "role": key[3],
                "job_id": key[4],
            }
        )
    return out


def main(argv: list[str] | None = None) -> None:
    args = argv if argv is not None else sys.argv[1:]
    clean_mode = False
    if "--clean" in args:
        clean_mode = True
        args = [a for a in args if a != "--clean"]

    if len(args) != 2:
        print(
            "Usage: python3 helper/merge.py <company_slug> <logs_dir> [--clean]\n"
            "Example:\n"
            "  python3 helper/merge.py Mistral_AI logs/Mistral_AI"
        )
        sys.exit(1)

    company_slug = args[0]
    logs_dir_arg = args[1]

    logs_dir = Path(logs_dir_arg).expanduser().resolve()
    if not logs_dir.is_dir():
        print(f"Logs directory not found or not a directory: {logs_dir}")
        sys.exit(1)

    # Derive human-readable company name and email domain
    company_name = company_slug.replace("_", " ").strip()
    domain = guess_domain_for_company(company_name)

    print(f"🔎 Merging logs from: {logs_dir}")
    print(f"🏢 Company: {company_name!r}")
    print(f"📧 Guessed email domain: {domain}")

    out_path = logs_dir / "jobs.csv"

    # Default: append into logs_dir/jobs.csv (then de-dupe). Use --clean to ignore existing.
    existing_rows = [] if clean_mode else read_existing_jobs(out_path)
    new_rows = read_log_rows(logs_dir, company_name=company_name, domain=domain)

    if not new_rows:
        print("No new rows found in logs (position_*.csv). Nothing to do.")
        return

    print(f"Found {len(new_rows)} new rows from logs.")

    merged = dedupe_rows(existing_rows + new_rows)
    print(f"Total rows after de-duplication: {len(merged)}")

    # Overwrite logs_dir/jobs.csv with merged content
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=JOBS_HEADER)
        writer.writeheader()
        for row in merged:
            writer.writerow(row)

    # Delete per-position inputs now that we have a consolidated sheet
    deleted = 0
    for csv_path in logs_dir.glob("position_*.csv"):
        try:
            csv_path.unlink()
            deleted += 1
        except Exception:
            pass

    mode_msg = "clean rebuilt" if clean_mode else "appended + de-duped"
    print(f"✅ {mode_msg}: {out_path}")
    print(f"🧹 Deleted {deleted} file(s): position_*.csv")


if __name__ == "__main__":
    main()
