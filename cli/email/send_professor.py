"""
Professor outreach email sender (YAML-driven).

Reads outreach YAMLs (one per school) and sends personalized emails
via the same Gmail-UI automation that powers `python3 main.py email`.

Run (from the Mailer/ directory):
  python3 main.py professor --yaml /path/to/MIT.yaml --preview --rows 2
  python3 main.py professor --yaml /path/to/Stanford.yaml --rows 4
  python3 main.py professor --yaml /path/to/MIT.yaml --tier 1
  python3 main.py professor --yaml /path/to/MIT.yaml --prof "Tim Kraska"
  python3 main.py professor --show-messaged
  python3 main.py professor --mark-replied kraska@mit.edu
  python3 main.py professor --mark-bounced someone@school.edu

YAML schema is documented in outreach/SCHEMA.md (two versions: v1 and v2).

The v2 schema (used by UT_Austin.yaml) is per-prof customized:
  - subject: full subject line, often wrapped in *...* for italic emphasis
  - intro: 1-2 sentence research paragraph (per prof) with **bold** paper names
  - bullets: 3 alignment bullets, picked from common.bullets_by_template[template]
  - alignment_template: one of {genai_llms, systems_distributed, databases,
                                networking, ml_systems, se_pl, computer_vision,
                                security}

The v1 schema (used by 35 other schools) is the original 3-fit-pair layout.

v2 mode triggers when a prof has BOTH `intro` and `alignment_template` set.
Otherwise the renderer falls back to v1.

Tracking who you've already messaged:
  - Every successful send appends a row to data/already_messaged.csv
  - On the next run, profs whose email is in the CSV are auto-skipped
  - Use --show-messaged to list them
  - Use --mark-replied <email> / --mark-bounced <email> to update status
  - Use --reset-messaged to clear the CSV (re-send to everyone)
  - Use --force to bypass the filter for a single run

Data: outreach/professors/<school>.yaml  |  Tracking: data/already_messaged.csv
Settings: config/settings.py
Reuses: cli.email.send_email.{login_gmail, open_gmail_inbox,
                              send_email_via_gmail_ui, _sf, _click_compose_button}
"""

from __future__ import annotations

import os
import sys
import argparse
import csv
import random
import re
import time
import yaml
from datetime import datetime
from pathlib import Path

# Reuse the existing Gmail-UI helpers from send_email.py
from cli.email.send_email import (
    _sf,
    login_gmail,
    open_gmail_inbox,
    send_email_via_gmail_ui,
)
from config import settings as config
from config import environment as p2


# -----------------------------------------------------------
# YAML loading
# -----------------------------------------------------------
def load_yaml(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"YAML not found: {path}")
    with open(path) as f:
        data = yaml.safe_load(f)
    if not data or 'professors' not in data:
        raise ValueError(f"Invalid YAML structure in {path}: missing 'professors' key")
    return data


# -----------------------------------------------------------
# Email rendering
# -----------------------------------------------------------
def _n_word(n: int) -> str:
    return {2: 'Two', 3: 'Three', 4: 'Four'}.get(n, str(n))


def _last_name(full_name: str) -> str:
    """Extract surname for the salutation. Handles 'Krähenbühl', 'van der Maaten' etc.

    Strategy: take the last whitespace-separated token, unless it looks like a
    lowercase particle (e.g. 'van', 'der', 'de', 'la'). For the names in the
    UT Austin doc, simple last-token works (Klivans, Grauman, Krähenbühl, etc.)
    """
    tokens = full_name.split()
    return tokens[-1] if tokens else full_name


def _strip_md(s: str) -> str:
    """Strip **bold**, *italic*, __underline__ markdown markers, leave the text.

    Used only for the Subject field (which is plain text in Gmail and CANNOT
    render formatting — the asterisks would show as literal text). For the
    body, we keep the markers so the formatted-typing path can apply real
    bold/italic/underline via Cmd+B / Cmd+I / Cmd+U keyboard shortcuts.
    """
    # Collapse **bold** and __underline__ to their inner text
    s = re.sub(r'\*\*([^*]+)\*\*', r'\1', s)
    s = re.sub(r'__([^_]+)__', r'\1', s)
    # Remove remaining single *italic* markers
    s = re.sub(r'\*([^*\n]+)\*', r'\1', s)
    s = s.replace('**', '').replace('__', '')
    return s


def is_v2(p: dict) -> bool:
    """v2 schema = per-prof customized with intro + alignment_template."""
    return bool(p.get('intro')) and bool(p.get('alignment_template'))


def _render_v2(p: dict, common: dict) -> tuple[str, str]:
    """Render the v2 layout (used by UT_Austin.yaml). Returns (subject, body).

    The subject is stripped of markdown (Gmail's Subject field is plain text).
    The body KEEPS its **bold** / *italic* / __underline__ markers so the
    renderer can apply real formatting via keyboard shortcuts in Gmail's
    rich-text compose mode.

    Note: the prof's surname is NOT bolded in the greeting — bolding the
    name looks like an AI tell. The salutation is just "Dear Professor X,".
    """
    name = p['name']
    last = _last_name(name)
    greeting = common['salutation'].format(last_name=last)

    # Pick bullets: prefer per-prof `bullets`, else look up by alignment_template
    bullets = p.get('bullets')
    if not bullets:
        tpl = p['alignment_template']
        bullets = common.get('bullets_by_template', {}).get(tpl, [])

    parts = [
        greeting,
        "",
        common['hope_line'].strip(),
        "",
        common['background'].strip(),
        "",
        p['intro'].strip(),
        "",
    ]
    for b in bullets:
        parts.append(f"- {b}")
    parts.append("")
    parts.append(common['closing'].strip())
    parts.append("")
    parts.append(common['resume_prompt'].strip())
    parts.append("")
    parts.append(common['thank_you'].strip())
    parts.append("")
    parts.append(common['sign_off'].strip())
    parts.append("")
    parts.append(common['signature'].strip())

    subject = _strip_md(p['subject']).strip()
    body = "\n".join(parts)  # keep **bold** / *italic* / __underline__ for the body
    return subject, body


def _render_v1(p: dict, common: dict) -> tuple[str, str]:
    """Render the v1 layout (used by MIT/Stanford/CMU/etc.). Returns (subject, body).

    v1 doesn't use markdown in the YAML source, so this is mostly a passthrough,
    but the same subject-stripped / body-kept structure is preserved.
    """
    # Safety check: v1 requires legacy common fields (education, experience,
    # reason_for_ms, fit_pairs, goals, ask). If a v2-only YAML (e.g. CMU)
    # accidentally routes a prof here (e.g. because the parser missed the
    # intro/alignment_template), bail out clearly so the user sees what
    # went wrong rather than a generic KeyError.
    required = ('education', 'experience', 'reason_for_ms', 'fit_pairs', 'goals', 'ask')
    missing = [k for k in required if k not in common]
    if missing or 'fit_pairs' not in p:
        raise ValueError(
            f"Cannot render v1 for prof {p.get('name', '?')!r} "
            f"(id={p.get('id', '?')}): common block missing {missing!r} "
            f"or prof missing 'fit_pairs'. This usually means the YAML "
            f"is a v2 schema but the prof lacks the required v2 fields "
            f"('intro' + 'alignment_template'). Re-run the YAML generator "
            f"or set --include-missing=false to skip."
        )
    name = p['name']
    last = _last_name(name)
    greeting = common['salutation'].format(last_name=last)
    parts = [greeting, ""]
    for blk in ('education', 'experience', 'reason_for_ms'):
        parts.append(common[blk].strip())
        parts.append("")
    parts.append(f"{_n_word(len(p['fit_pairs']))} things stand out about your work, and why I think I'd fit:")
    parts.append("")
    for pair in p['fit_pairs']:
        parts.append(f"* {pair['their_work']}")
        parts.append(f"  My fit: {pair['my_fit']}")
        parts.append("")
    parts.append(common['goals'].strip())
    parts.append("")
    parts.append(common['ask'].strip())
    parts.append("")
    parts.append(common['signature'].strip())

    subject = _strip_md(p['subject']).strip()
    body = "\n".join(parts)
    return subject, body


def render_email(p: dict, common: dict) -> tuple[str, str]:
    """Dispatch to v1 or v2 render based on prof schema. Returns (subject, body)."""
    if is_v2(p):
        return _render_v2(p, common)
    return _render_v1(p, common)


# -----------------------------------------------------------
# Filtering
# -----------------------------------------------------------
def filter_profs(profs: list, args: argparse.Namespace) -> list:
    out = []
    for p in profs:
        if args.tier and p.get('tier') != args.tier:
            continue
        if args.prof and args.prof.lower() not in p['name'].lower():
            continue
        if args.email and p.get('email', '').lower() != args.email.lower():
            continue
        # SKIP'd profs (Emeritus, Consulting, etc.) are filtered out by
        # default. Use --include-missing to override.
        if p.get('is_skipped') and not args.include_missing:
            continue
        if p.get('email') in (None, '', 'TBD', 'UNKNOWN'):
            if not args.include_missing:
                continue
        out.append(p)
    return out


# -----------------------------------------------------------
# Preview mode (no send)
# -----------------------------------------------------------
def preview(yaml_path: Path, profs: list, common: dict, args: argparse.Namespace | None = None) -> None:
    print(f"\n{'='*80}")
    print(f"PREVIEW: {yaml_path}")
    schema = "v2 (per-prof customised, **bold** + *italic* + bullets)" if any(is_v2(p) for p in profs) else "v1 (3 fit_pairs)"
    print(f"Schema: {schema}")

    # Categorise profs by what filter will remove them
    messaged = set() if (args and args.force) else _read_messaged_csv()
    skipped_flag = [p for p in profs if p.get('is_skipped') and not (args and args.include_missing)]
    tbd = [p for p in profs if (p.get('email') in (None, '', 'TBD', 'UNKNOWN')
                             and not (args and args.include_missing)
                             and not p.get('is_skipped'))]
    in_csv = [p for p in profs if p.get('email', '').lower() in messaged and not (args and args.force)]
    eligible = [p for p in profs if (p.get('email', '').lower() not in messaged
                                      and p.get('email') not in (None, '', 'TBD', 'UNKNOWN')
                                      and not p.get('is_skipped'))]

    print(f"Total in YAML: {len(profs)}")
    if skipped_flag:
        print(f"  {len(skipped_flag)} filtered (marked SKIP in doc — Emeritus / Consulting / etc.) — won't be sent:")
        for p in skipped_flag:
            print(f"    #{p['rank']:>2}  {p['name']:<28}  email={p.get('email') or '(empty)'}  [use --include-missing to send anyway]")
    if tbd:
        print(f"  {len(tbd)} filtered (missing email: TBD/UNKNOWN) — won't be sent:")
        for p in tbd:
            print(f"    #{p['rank']:>2}  {p['name']:<28}  email={p.get('email') or '(empty)'}")
    if in_csv and not (args and args.force):
        print(f"  {len(in_csv)} filtered (already in already_messaged.csv) — won't be sent")
    if not (args and args.force):
        print(f"Would actually send: {len(eligible)}")
    else:
        print(f"Showing: {len(profs)} prof(s) — nothing will be sent")
    print(f"{'='*80}\n")

    for i, p in enumerate(profs, 1):
        skip_tag = ""
        if p.get('is_skipped') and not (args and args.include_missing):
            skip_tag = "  [SKIP — marked SKIP in doc (Emeritus/Consulting)]"
        elif p.get('email', '').lower() in messaged and not (args and args.force):
            skip_tag = "  [SKIP — already in already_messaged.csv]"
        subject, body = render_email(p, common)
        v2_tag = " [v2]" if is_v2(p) else " [v1]"
        align = f" | alignment: {p['alignment_template']}" if p.get('alignment_template') else ""
        print(f"\n--- [{i}/{len(profs)}] #{p['rank']} {p['name']}  ({p.get('title', '')}){v2_tag} ---{skip_tag}")
        print(f"  email: {p.get('email', 'MISSING')}")
        print(f"  tier:  {p.get('tier', '?')}")
        print(f"  likelihood: {p.get('response_likelihood', '?')}{align}")
        if p.get('notes'):
            print(f"  notes:")
            for n in p['notes']:
                print(f"    - {n}")
        print()
        print(f"--- SUBJECT ---\n{subject}\n")
        print(f"--- BODY ---\n{body}\n")


# -----------------------------------------------------------
# Sent log (CSV-based, so we don't double-send)
# -----------------------------------------------------------
# Track every prof we've messaged. Schema:
#   email, name, school, title, research_area, alignment_template,
#   subject, sent_at, status, first_reply_at, notes
# Status values: sent | replied | bounced | no_response | declined | interested
ALREADY_MESSAGED_CSV = p2.DATA_DIR / 'already_messaged.csv'

CSV_FIELDS = [
    'email', 'name', 'school', 'title', 'research_area',
    'alignment_template', 'subject', 'sent_at', 'status',
    'first_reply_at', 'notes',
]


def _read_messaged_csv() -> set[str]:
    """Return a set of email addresses that are in the CSV (any status)."""
    if not ALREADY_MESSAGED_CSV.exists():
        return set()
    emails = set()
    with open(ALREADY_MESSAGED_CSV, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            e = (row.get('email') or '').strip().lower()
            if e:
                emails.add(e)
    return emails


def _read_messaged_csv_rows() -> list[dict]:
    """Return all rows of the CSV (for --show-messaged)."""
    if not ALREADY_MESSAGED_CSV.exists():
        return []
    with open(ALREADY_MESSAGED_CSV, newline='') as f:
        return list(csv.DictReader(f))


def _write_messaged(p: dict, school: str) -> None:
    """Append a new 'sent' row for the given prof."""
    ALREADY_MESSAGED_CSV.parent.mkdir(parents=True, exist_ok=True)
    file_exists = ALREADY_MESSAGED_CSV.exists()
    with open(ALREADY_MESSAGED_CSV, 'a', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if not file_exists:
            writer.writeheader()
        writer.writerow({
            'email': (p.get('email') or '').strip().lower(),
            'name': p.get('name', ''),
            'school': school,
            'title': p.get('title', ''),
            'research_area': p.get('research_areas', ''),
            'alignment_template': p.get('alignment_template', ''),
            'subject': p.get('subject', ''),
            'sent_at': datetime.now().isoformat(timespec='seconds'),
            'status': 'sent',
            'first_reply_at': '',
            'notes': '',
        })


def _update_messaged_status(email: str, new_status: str, notes: str = '') -> bool:
    """Update an existing row's status (and optionally notes). Returns True if found."""
    email = email.strip().lower()
    rows = _read_messaged_csv_rows()
    if not rows:
        return False
    found = False
    for row in rows:
        if (row.get('email') or '').strip().lower() == email:
            row['status'] = new_status
            if new_status in ('replied', 'interested', 'declined'):
                if not row.get('first_reply_at'):
                    row['first_reply_at'] = datetime.now().isoformat(timespec='seconds')
            if notes:
                row['notes'] = notes
            found = True
            break
    if not found:
        return False
    with open(ALREADY_MESSAGED_CSV, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return True


def _show_messaged(filter_status: str | None = None) -> None:
    """Print the already_messaged.csv in a readable table."""
    if not ALREADY_MESSAGED_CSV.exists():
        print(f"No one messaged yet. File doesn't exist: {ALREADY_MESSAGED_CSV}")
        return

    rows = _read_messaged_csv_rows()
    if filter_status:
        rows = [r for r in rows if r.get('status', '').lower() == filter_status.lower()]

    print(f"\n{'='*100}")
    print(f"ALREADY MESSAGED: {ALREADY_MESSAGED_CSV}")
    print(f"Filter: status = {filter_status!r}" if filter_status else "Filter: (none — all entries)")
    print(f"Total entries: {len(rows)}")
    print(f"{'='*100}\n")

    if not rows:
        print("  (no matching entries)")
        return

    # Header
    print(f"  {'sent_at':<19}  {'status':<14}  {'email':<32}  {'name':<26}  {'school':<12}  subject")
    print(f"  {'-'*19}  {'-'*14}  {'-'*32}  {'-'*26}  {'-'*12}  {'-'*60}")

    # Sort by sent_at (most recent first)
    rows.sort(key=lambda r: r.get('sent_at', ''), reverse=True)

    for r in rows:
        sent = r.get('sent_at', '')[:19]
        status = r.get('status', '')
        email = r.get('email', '')
        name = r.get('name', '')[:25]
        school = r.get('school', '')
        subject = r.get('subject', '')[:60]
        print(f"  {sent:<19}  {status:<14}  {email:<32}  {name:<26}  {school:<12}  {subject}")
        if r.get('first_reply_at'):
            print(f"  {'':>19}  {'':>14}  └─ first_reply_at: {r['first_reply_at']}")
        if r.get('notes'):
            print(f"  {'':>19}  {'':>14}  └─ notes: {r['notes']}")


def _reset_messaged() -> None:
    """Delete the CSV (after printing what's about to be lost and asking confirmation)."""
    rows = _read_messaged_csv_rows()
    if not rows:
        print("already_messaged.csv is empty or doesn't exist. Nothing to reset.")
        return
    print(f"\nWARNING: This will delete {len(rows)} entries from {ALREADY_MESSAGED_CSV}.")
    print("  These profs will be re-sent to on the next run unless you --force-skip them.")
    print("\n  First 5 entries that will be lost:")
    for r in rows[:5]:
        print(f"    {r.get('sent_at', '')}  {r.get('email', '')}  {r.get('name', '')}")
    if len(rows) > 5:
        print(f"    ... and {len(rows) - 5} more")
    print()
    confirm = input(f"Type 'reset' to confirm: ").strip()
    if confirm == 'reset':
        ALREADY_MESSAGED_CSV.unlink()
        print(f"Deleted {ALREADY_MESSAGED_CSV}")
    else:
        print("Aborted — CSV not touched.")


# -----------------------------------------------------------
# Send mode
# -----------------------------------------------------------
def send(yaml_path: Path, profs: list, common: dict, args: argparse.Namespace) -> None:
    from seleniumbase import SB

    # Filter out already-messaged (in data/already_messaged.csv) unless --force
    # Also filter out profs marked SKIP in the YAML (Emeritus/Consulting)
    # unless --include-missing
    sent = set() if args.force else _read_messaged_csv()
    to_send = [p for p in profs
               if (p.get('email') or '').lower() not in sent
               and (not p.get('is_skipped') or args.include_missing)
               and (p.get('email') or '').lower() not in {'tbd', ''}]
    skipped = [p for p in profs if p not in to_send]

    print(f"\nYAML: {yaml_path}")
    print(f"Total profs matching filter: {len(profs)}")
    print(f"Already sent (will skip): {len(skipped)}")
    print(f"To send: {len(to_send)}")
    if args.dry_run:
        print("\nDRY RUN — showing only, nothing will be sent\n")
        for p in to_send[:args.rows]:
            print(f"  {p['name']} <{p['email']}>")
        return

    if not to_send:
        print("Nothing to send.")
        return

    print(f"\nLaunching browser (headed=True so you can see and handle OTP)...\n")

    sent_count = 0
    failed_count = 0
    school = yaml_path.stem

    with SB(uc=True, headed=True) as sb:
        if not login_gmail(sb):
            print("Stopping because Gmail login did not succeed.")
            time.sleep(_sf(5))
            return

        open_gmail_inbox(sb)

        for i, p in enumerate(to_send):
            email = p.get('email')
            name = p.get('name', 'Unknown')
            subject, body = render_email(p, common)

            print(f"\n[{i+1}/{len(to_send)}] Sending to {name} <{email}>")
            print(f"  Subject: {subject[:80]}{'...' if len(subject) > 80 else ''}")

            ok = send_email_via_gmail_ui(sb, email, subject, body)
            if ok:
                sent_count += 1
                _write_messaged(p, school)
                print(f"  OK #{sent_count}  → appended to {ALREADY_MESSAGED_CSV.name}")
            else:
                failed_count += 1
                print(f"  FAILED #{failed_count}")

            # Pacing between emails
            if i < len(to_send) - 1:
                delay = _sf(random.uniform(120, 240))
                print(f"  Waiting {delay:.0f}s before next email...")
                time.sleep(delay)

    print(f"\n{'='*60}")
    print(f"DONE. Sent: {sent_count}, Failed: {failed_count}, Skipped: {len(skipped)}")
    print(f"Tracking: {ALREADY_MESSAGED_CSV}")
    print(f"{'='*60}\n")


# -----------------------------------------------------------
# Main
# -----------------------------------------------------------
def main() -> None:
    p2.LOGS_DIR.mkdir(parents=True, exist_ok=True)

    ap = argparse.ArgumentParser(
        description="Send personalized professor outreach emails via Gmail UI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python3 main.py professor --yaml outreach/professors/MIT.yaml --preview --rows 2\n"
            "  python3 main.py professor --yaml outreach/professors/Stanford.yaml --tier 1\n"
            "  python3 main.py professor --yaml outreach/professors/MIT.yaml --prof 'Tim Kraska'\n"
            "  python3 main.py professor --yaml outreach/professors/MIT.yaml --rows 4\n"
            "  python3 main.py professor --yaml outreach/professors/MIT.yaml --dry-run\n"
            "  python3 main.py professor --show-messaged\n"
            "  python3 main.py professor --show-messaged --status replied\n"
            "  python3 main.py professor --mark-replied kraska@mit.edu\n"
            "  python3 main.py professor --mark-bounced bad@school.edu\n"
            "  python3 main.py professor --reset-messaged\n"
        ),
    )
    ap.add_argument('--yaml', type=Path, default=None,
                    help='Path to outreach/professors/<school>.yaml (not required for --show-messaged/--mark-*/--reset-messaged)')
    ap.add_argument('--preview', action='store_true',
                    help='Print emails to terminal; do not send')
    ap.add_argument('--dry-run', action='store_true',
                    help='Show what would be sent without launching browser')
    ap.add_argument('--rows', type=int, default=0,
                    help='Limit to first N matching profs (0 = all)')
    ap.add_argument('--tier', type=int, choices=[1, 2, 3], default=None,
                    help='Only send to profs at this tier (1=very high, 2=high, 3=other)')
    ap.add_argument('--prof', type=str, default=None,
                    help='Only send to a specific prof (substring match on name)')
    ap.add_argument('--email', type=str, default=None,
                    help='Only send to a specific email')
    ap.add_argument('--include-missing', action='store_true',
                    help='Include profs with TBD/UNKNOWN email (default: skip)')
    ap.add_argument('--force', action='store_true',
                    help='Re-send even if already in already_messaged.csv (DANGEROUS — profs will get duplicate emails)')

    # Tracking flags (don't require --yaml)
    ap.add_argument('--show-messaged', action='store_true',
                    help='List all profs in data/already_messaged.csv and exit')
    ap.add_argument('--status', type=str, default=None,
                    help='Filter --show-messaged by status (e.g. sent, replied, bounced)')
    ap.add_argument('--mark-replied', type=str, metavar='EMAIL', default=None,
                    help='Mark a prof as replied (sets status=replied, first_reply_at=now)')
    ap.add_argument('--mark-bounced', type=str, metavar='EMAIL', default=None,
                    help='Mark a prof as bounced (sets status=bounced)')
    ap.add_argument('--mark-declined', type=str, metavar='EMAIL', default=None,
                    help='Mark a prof as declined (sets status=declined)')
    ap.add_argument('--mark-interested', type=str, metavar='EMAIL', default=None,
                    help='Mark a prof as interested (sets status=interested, first_reply_at=now)')
    ap.add_argument('--reset-messaged', action='store_true',
                    help='Delete already_messaged.csv (DANGEROUS — re-sends to everyone)')

    args = ap.parse_args()

    # --- Tracking-only commands (don't require --yaml) ---
    if args.show_messaged:
        _show_messaged(filter_status=args.status)
        return
    if args.mark_replied:
        if _update_messaged_status(args.mark_replied, 'replied'):
            print(f"  Marked {args.mark_replied} as REPLIED.")
        else:
            print(f"  {args.mark_replied} not found in {ALREADY_MESSAGED_CSV.name}.")
        return
    if args.mark_bounced:
        if _update_messaged_status(args.mark_bounced, 'bounced'):
            print(f"  Marked {args.mark_bounced} as BOUNCED.")
        else:
            print(f"  {args.mark_bounced} not found in {ALREADY_MESSAGED_CSV.name}.")
        return
    if args.mark_declined:
        if _update_messaged_status(args.mark_declined, 'declined'):
            print(f"  Marked {args.mark_declined} as DECLINED.")
        else:
            print(f"  {args.mark_declined} not found in {ALREADY_MESSAGED_CSV.name}.")
        return
    if args.mark_interested:
        if _update_messaged_status(args.mark_interested, 'interested'):
            print(f"  Marked {args.mark_interested} as INTERESTED.")
        else:
            print(f"  {args.mark_interested} not found in {ALREADY_MESSAGED_CSV.name}.")
        return
    if args.reset_messaged:
        _reset_messaged()
        return

    # --- Send commands (require --yaml) ---
    if not args.yaml:
        ap.error("--yaml is required unless using --show-messaged / --mark-* / --reset-messaged")

    data = load_yaml(args.yaml)
    common = data['common']
    profs = data['professors']

    profs = filter_profs(profs, args)

    if args.rows and len(profs) > args.rows:
        profs = profs[:args.rows]

    if not profs:
        print(f"No matching profs in {args.yaml}.")
        return

    if args.preview or args.dry_run:
        # Pass the unfiltered list so preview can categorize the SKIP'd
        # and missing-email profs separately.
        preview(args.yaml, data['professors'], common, args)
    else:
        send(args.yaml, profs, common, args)


if __name__ == '__main__':
    main()
