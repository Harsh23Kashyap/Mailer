"""
Professor outreach email sender (YAML-driven).

Reads outreach YAMLs (one per school) and sends personalized emails
via the same Gmail-UI automation that powers `python3 main.py email`.

Run (from the Mailer/ directory):
  python3 main.py professor --yaml /path/to/MIT.yaml --preview --rows 2
  python3 main.py professor --yaml /path/to/Stanford.yaml --rows 4
  python3 main.py professor --yaml /path/to/MIT.yaml --tier 1
  python3 main.py professor --yaml /path/to/MIT.yaml --prof "Tim Kraska"

YAML schema is documented in outreach/SCHEMA.md.

Data: outreach/professors/<school>.yaml  |  Settings: config/settings.py
Reuses: cli.email.send_email.{login_gmail, open_gmail_inbox,
                              send_email_via_gmail_ui, _sf, _click_compose_button}
"""

from __future__ import annotations

import os
import sys
import argparse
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
# Email rendering (mirrors MIT.preview.txt logic)
# -----------------------------------------------------------
def _n_word(n: int) -> str:
    return {2: 'Two', 3: 'Three', 4: 'Four'}.get(n, str(n))


def render_email(p: dict, common: dict) -> str:
    """Render the full email body (subject + greeting + content + signature)."""
    name = p['name']
    # Get last name for salutation
    last = name.split()[-1]
    greeting = common['salutation'].format(last_name=last)
    parts = [f"Subject: {p['subject']}", "", greeting, ""]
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
    return "\n".join(parts)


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
        if p.get('email') in (None, '', 'TBD', 'UNKNOWN'):
            if not args.include_missing:
                continue
        out.append(p)
    return out


# -----------------------------------------------------------
# Preview mode (no send)
# -----------------------------------------------------------
def preview(yaml_path: Path, profs: list, common: dict) -> None:
    print(f"\n{'='*80}")
    print(f"PREVIEW: {yaml_path}")
    print(f"Showing {len(profs)} prof(s) — nothing will be sent")
    print(f"{'='*80}\n")
    for i, p in enumerate(profs, 1):
        body = render_email(p, common)
        print(f"\n--- [{i}/{len(profs)}] #{p['rank']} {p['name']}  ({p.get('title', '')}) ---")
        print(f"  email: {p.get('email', 'MISSING')}")
        print(f"  tier:  {p.get('tier', '?')}")
        print(f"  likelihood: {p.get('response_likelihood', '?')}")
        if p.get('notes'):
            print(f"  notes:")
            for n in p['notes']:
                print(f"    - {n}")
        print()
        print(body)
        print()


# -----------------------------------------------------------
# Sent log (so we don't double-send)
# -----------------------------------------------------------
SENT_LOG = p2.LOGS_DIR / 'professor_sent.log'

def _read_sent_log() -> set[str]:
    if not SENT_LOG.exists():
        return set()
    with open(SENT_LOG) as f:
        return {line.strip().split('\t')[0] for line in f if line.strip()}

def _write_sent(email: str, school: str, name: str) -> None:
    SENT_LOG.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().isoformat(timespec='seconds')
    with open(SENT_LOG, 'a') as f:
        f.write(f"{email}\t{school}\t{name}\t{ts}\n")


# -----------------------------------------------------------
# Send mode
# -----------------------------------------------------------
def send(yaml_path: Path, profs: list, common: dict, args: argparse.Namespace) -> None:
    from seleniumbase import SB

    # Filter out already-sent unless --force
    sent = set() if args.force else _read_sent_log()
    to_send = [p for p in profs if p.get('email') not in sent]
    skipped = [p for p in profs if p.get('email') in sent]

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
            subject = p['subject']
            body = render_email(p, common)

            print(f"\n[{i+1}/{len(to_send)}] Sending to {name} <{email}>")
            print(f"  Subject: {subject[:80]}{'...' if len(subject) > 80 else ''}")

            ok = send_email_via_gmail_ui(sb, email, subject, body)
            if ok:
                sent_count += 1
                _write_sent(email, school, name)
                print(f"  OK #{sent_count}")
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
    print(f"Sent log: {SENT_LOG}")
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
        ),
    )
    ap.add_argument('--yaml', type=Path, required=True,
                    help='Path to outreach/professors/<school>.yaml')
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
                    help='Re-send even if already in sent log')
    args = ap.parse_args()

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
        preview(args.yaml, profs, common)
    else:
        send(args.yaml, profs, common, args)


if __name__ == '__main__':
    main()
