#!/usr/bin/env python3.11
"""Rebuild/merge faculty into data/jobs.csv from sources + web enrichment."""
from __future__ import annotations

import csv
import re
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT / "data" / "jobs.csv"
MASTER = ROOT / "logs/University" / "AI CS Faculty List.cleaned.csv"
SRC = ROOT / "logs/University" / "AI CS Faculty List.csv"

SKIP_EMAILS = {
    "tamille@eecs.berkeley.edu", "riamelendres@berkeley.edu", "sarunyon@berkeley.edu",
    "iaortega657@berkeley.edu", "angie@cs.berkeley.edu", "alexandersandoval@eecs.berkeley.edu",
    "atchley@berkeley.edu", "jessicagamble@berkeley.edu", "cmjones@eecs.berkeley.edu",
    "cchinen@berkeley.edu", "parlab-admin@eecs.berkeley.edu", "theoryadmin@eecs.berkeley.edu",
    "president@cmu.edu", "webmaster@cs.columbia.edu", "finance@cs.ox.ac.uk",
    "enquiries@cs.ox.ac.uk",
}

AI_KW = re.compile(
    r"artificial intelligence|machine learning|deep learning|computer vision|robotics|"
    r"\bnlp\b|natural language|neural|reinforcement|generative|llm|data science|"
    r"statistics|data mining|computational biology|cybersecurity|quantum information",
    re.I,
)
DS_KW = re.compile(r"data science|statistics|data mining|computational", re.I)


def fetch(url: str, timeout: int = 20) -> str:
    """Fetch HTML; Oxford often resets urllib — fall back to curl."""
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        return urlopen(req, timeout=timeout).read().decode("utf-8", errors="replace")
    except OSError:
        r = subprocess.run(
            ["curl", "-sL", "-A", "Mozilla/5.0", "--max-time", str(timeout), url],
            capture_output=True,
            text=True,
        )
        return r.stdout


def classify_area(title: str, extra: str = "") -> str:
    text = f"{title} {extra}"
    if DS_KW.search(text) and not AI_KW.search(text):
        return "DS"
    if AI_KW.search(text):
        return "AI/ML"
    return "General Research"


def valid_email(email: str) -> bool:
    email = (email or "").strip().lower().replace("labrinid+@", "labrinid@")
    if email in SKIP_EMAILS or email.count("@") != 1:
        return False
    local, dom = email.split("@")
    return bool(local and "." in dom and "admin@" not in email)


def berkeley_map() -> dict[str, str]:
    html = fetch("https://www2.eecs.berkeley.edu/Faculty/Lists/CS/list.html", timeout=30)
    out: dict[str, str] = {}
    for m in re.finditer(
        r'<a href="/Faculty/Homepages/[^"]+\.html">([^<]+)</a>\s*</h3>(.*?)(?=<h3>|$)',
        html,
        re.DOTALL | re.I,
    ):
        name = re.sub(r"\s+", " ", m.group(1).strip())
        pre = m.group(2).split("Assistants:")[0]
        emails = re.findall(r"([\w.+-]+@(?:[\w.-]+\.)?berkeley\.edu)", pre, re.I)
        if emails:
            out[emails[0].lower()] = name
    return out


def oxford_faculty() -> list[dict]:
    html = fetch("https://www.cs.ox.ac.uk/people/faculty.html")
    soup = BeautifulSoup(html, "html.parser")
    rows: list[dict] = []
    seen_urls: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("/people/") or href == "/people/":
            continue
        name = a.get_text(" ", strip=True).replace("\xa0", " ")
        if not name or len(name) < 4:
            continue
        url = f"https://www.cs.ox.ac.uk{href}"
        if url in seen_urls:
            continue
        seen_urls.add(url)
        try:
            phtml = fetch(url, timeout=12)
            emails = re.findall(r"([\w.+-]+@cs\.ox\.ac\.uk)", phtml, re.I)
            email = emails[0].lower() if emails else ""
        except Exception:
            email = ""
        if not valid_email(email):
            continue
        snippet = BeautifulSoup(phtml, "html.parser").get_text(" ", strip=True)[:6000]
        rows.append({
            "name": name,
            "email": email,
            "company": "University of Oxford",
            "role": "Research Internship",
            "job_id": classify_area("", snippet),
        })
        time.sleep(0.12)
    return rows


def _columbia_display_name(raw: str) -> str:
    raw = raw.strip().split("\n")[0].strip()
    if "," in raw:
        last, first = raw.split(",", 1)
        return f"{first.strip()} {last.strip()}"
    return raw


def columbia_faculty() -> list[dict]:
    html = fetch("https://www.cs.columbia.edu/people/faculty/")
    soup = BeautifulSoup(html, "html.parser")
    rows: list[dict] = []
    for row in soup.select("div.faculty-row"):
        det = row.select_one("div.faculty-details")
        if not det:
            continue
        lines = [l.strip() for l in det.get_text("\n", strip=True).split("\n") if l.strip()]
        if not lines:
            continue
        name = _columbia_display_name(lines[0])
        mail = row.select_one('a[href^="mailto:"]')
        if not mail:
            continue
        email = mail["href"].replace("mailto:", "").split("?")[0].strip().lower()
        if not valid_email(email) or "columbia.edu" not in email:
            continue
        title = lines[1] if len(lines) > 1 else ""
        rows.append({
            "name": name,
            "email": email,
            "company": "Columbia University",
            "role": "Research Internship",
            "job_id": classify_area(title),
        })
    return rows


UBC_PASTE = ROOT / "logs/University" / "ubc_faculty_paste.txt"
UBC_EMAIL_RE = re.compile(
    r"^([\w.+-]+@(?:cs\.ubc\.ca|ubc\.ca|science\.ubc\.ca|mail\.ubc\.ca|bcchr\.ca|gmail\.com|google\.com))\s*(?:-\s*(.*))?$",
    re.I,
)


def _normalize_cornell_email(line: str) -> str:
    norm = line.strip()
    replacements = [
        (r"\s*\[at\]\s*", "@"),
        (r"\s+at\s+", "@"),
        (r"\s+AT\s+", "@"),
        (r"-AT-", "@"),
        (r"\s*\[dot\]\s*", "."),
        (r"\s+dot\s+", "."),
        (r"\s+DOT\s+", "."),
        (r"-DOT-", "."),
    ]
    for pat, rep in replacements:
        norm = re.sub(pat, rep, norm, flags=re.I)
    m = re.search(r"([\w.+-]+@(?:cs\.)?cornell\.edu)", norm, re.I)
    return m.group(1).lower() if m else ""


CORNELL_EMAIL_FIXES = {
    "name@cornell.edu": "tapomayukh@cornell.edu",
    "kleinber@cs.cornell.edu": "kleinberg@cornell.edu",
    "kuanfang@cornell [dot] edu": "kuanfang@cornell.edu",
}


def cornell_faculty() -> list[dict]:
    rows: list[dict] = []
    for page in range(0, 12):
        url = f"https://www.cs.cornell.edu/directory?page={page}"
        html = fetch(url, timeout=25)
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select(".views-row")
        if not cards:
            break
        for card in cards:
            text = card.get_text("\n", strip=True)
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            if not lines:
                continue
            name = lines[0]
            if name in ("View Details", "Contact", "Research Areas"):
                continue
            email = ""
            mail = card.select_one('a[href^="mailto:"]')
            if mail:
                email = mail["href"].replace("mailto:", "").split("?")[0].strip().lower()
            else:
                for line in lines:
                    if re.search(r"@|\[at\]|\[dot\]| at | AT | dot | DOT |-AT-|-DOT-", line, re.I):
                        email = _normalize_cornell_email(line)
                        if email:
                            break
                if not email:
                    hint = re.search(r"NAME:\s*(\w+)", text, re.I)
                    if hint:
                        email = f"{hint.group(1).lower()}@cornell.edu"
            if not valid_email(email) or "cornell.edu" not in email:
                continue
            areas = ""
            if "Research Areas" in lines:
                idx = lines.index("Research Areas")
                chunk = []
                for line in lines[idx + 1 :]:
                    if line in ("View Details",) or len(line) > 120:
                        break
                    chunk.append(line)
                areas = "; ".join(chunk)
            rows.append({
                "name": name,
                "email": email,
                "company": "Cornell University",
                "role": "Research Internship",
                "job_id": classify_area(areas),
            })
    manual = [
        ("Kuan Fang", "kuanfang@cornell.edu", "AI/ML"),
        ("Bharath Hariharan", "bharathh@cs.cornell.edu", "AI/ML"),
    ]
    out = []
    by_email: dict[str, dict] = {}
    for r in rows:
        r = dict(r)
        r["email"] = CORNELL_EMAIL_FIXES.get(r["email"], r["email"])
        if r["email"] == "kleinberg@cornell.edu":
            r["job_id"] = "AI/ML"
        by_email[r["email"]] = r
    for name, email, area in manual:
        by_email[email] = {
            "name": name,
            "email": email,
            "company": "Cornell University",
            "role": "Research Internship",
            "job_id": area,
        }
    return list(by_email.values())


def ubc_faculty() -> list[dict]:
    if not UBC_PASTE.exists():
        return []
    lines = [l.strip() for l in UBC_PASTE.read_text().splitlines() if l.strip()]
    rows: list[dict] = []
    pending_name: str | None = None
    for line in lines:
        em = UBC_EMAIL_RE.match(line)
        if em:
            email = em.group(1).lower()
            areas = (em.group(2) or "").strip()
            name = pending_name or email.split("@")[0]
            pending_name = None
            rows.append({
                "name": name,
                "email": email,
                "company": "University of British Columbia",
                "role": "Research Internship",
                "job_id": classify_area(areas),
            })
        elif "@" not in line:
            name = line.split(" - ")[0].strip()
            if len(name) >= 3:
                pending_name = name
    return rows


def load_existing_jobs() -> dict[str, dict]:
    if not JOBS.exists():
        return {}
    return {r["email"].lower(): r for r in csv.DictReader(JOBS.open())}


def parse_source_csv(berkeley_by_email: dict[str, str]) -> dict[str, dict]:
    """Parse logs/University/AI CS Faculty List.csv (same logic as before)."""
    # ... inline minimal parser
    TITLE_ONLY = {
        "professor", "assistant professor", "associate professor", "assistants:", "assistants", "name",
    }
    UNI_MAP = {
        "harvard": "Harvard University", "cmu": "Carnegie Mellon University",
        "university of california, berkeley": "University of California, Berkeley",
        "cambridge": "University of Cambridge", "nus": "National University of Singapore",
        "ntu": "Nanyang Technological University, Singapore",
    }
    by_email: dict[str, dict] = {}

    def norm_uni(u: str) -> str:
        return UNI_MAP.get((u or "").strip().lower(), (u or "").strip())

    with SRC.open(newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f):
            if not row or row[0].strip().lower() == "name":
                continue
            email = ""
            name = row[0].strip() if row else ""
            uni = ""
            area = ""
            if len(row) >= 2 and "@" in row[1]:
                name, email, uni = row[0], row[1], row[2] if len(row) > 2 else ""
                area = row[3] if len(row) > 3 else ""
            elif len(row) >= 7 and "@" in row[-1]:
                name, uni, area, email = row[0], row[3], row[4], row[-1]
            else:
                continue
            email = email.strip().lower().replace("labrinid+@", "labrinid@")
            uni = norm_uni(uni)
            if not valid_email(email) or not uni:
                continue
            if "berkeley" in uni.lower():
                lookup = berkeley_by_email.get(email)
                if lookup:
                    name = lookup
                elif name.lower() in TITLE_ONLY or name.lower().startswith("professor"):
                    continue
            elif name.lower() in TITLE_ONLY or name.lower().startswith("below the"):
                continue
            rec = {
                "name": name.strip().strip(","),
                "email": email,
                "company": uni,
                "role": "Research Internship",
                "job_id": (area or "").strip() or "Other CS",
            }
            by_email[email] = rec
    return by_email


def main() -> None:
    if not BeautifulSoup:
        raise SystemExit("pip install beautifulsoup4")

    print("Loading Berkeley names...")
    bmap = berkeley_map()
    by_email = parse_source_csv(bmap)
    print(f"  From source CSV: {len(by_email)}")

    print("Merging existing jobs.csv...")
    by_email.update(load_existing_jobs())
    print(f"  After jobs.csv: {len(by_email)}")

    print("Adding UBC...")
    for r in ubc_faculty():
        by_email[r["email"]] = r

    print("Scraping Cornell directory...")
    for r in cornell_faculty():
        by_email[r["email"]] = r

    print("Scraping Columbia (may take ~10s)...")
    for r in columbia_faculty():
        by_email[r["email"]] = r
    print(f"  Total so far: {len(by_email)}")

    print("Scraping Oxford profiles (this takes a few minutes)...")
    ox_count = 0
    for r in oxford_faculty():
        by_email[r["email"]] = r
        ox_count += 1
    print(f"  Oxford added: {ox_count}")

    final = sorted(by_email.values(), key=lambda x: (x["company"].lower(), x["name"].lower()))
    fields = ["name", "email", "company", "role", "job_id"]
    for path in (JOBS, MASTER):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(final)

    from collections import Counter
    c = Counter(r["company"] for r in final)
    print(f"\nWrote {len(final)} rows to {JOBS}")
    for uni, n in c.most_common():
        print(f"  {n:4d}  {uni}")


if __name__ == "__main__":
    main()
