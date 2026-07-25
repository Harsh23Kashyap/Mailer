#!/usr/bin/env python3
"""Mailer — single entry point for Gmail email and LinkedIn automation."""

from __future__ import annotations

import argparse
import runpy
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@dataclass(frozen=True)
class LinkedInCommand:
    module: str
    legacy_argv0: str
    summary: str
    detail: str
    examples: tuple[str, ...]


LINKEDIN_COMMANDS: dict[str, LinkedInCommand] = {
    "reengage": LinkedInCommand(
        "linkedin.reengage_outreach",
        "linkedin_reengage",
        "Ghosted inbox re-engage (curious questions, no job tone)",
        "Scans your messaging inbox for 1st-degree threads where you sent last, "
        "they never replied, and last activity is at least 7 days ago. Uses profile "
        "photos + OpenAI for personalization.",
        (
            "python3 main.py linkedin reengage --dry-run --max-sends 50",
            "python3 main.py linkedin reengage --dry-run --inbox-limit 200",
            "python3 main.py linkedin reengage --send --max-sends 100",
            "python3 main.py linkedin reengage --send --min-days 10 --cooldown-days 30",
            "python3 main.py linkedin reengage --send --start-from 100 --inbox-limit 200",
            "python3 main.py linkedin reengage --send --force-resend   # ignore 30d log",
        ),
    ),
    "screenshot": LinkedInCommand(
        "linkedin.screenshot_outreach",
        "linkedin_screenshot_outreach",
        "People search screenshots → draft/send DMs",
        "Scrolls LinkedIn People search, screenshots result batches, drafts messages "
        "(vision or templates). With --send: profile visit, thread check, composer send.",
        (
            "python3 main.py linkedin screenshot --company Microsoft --pages 3",
            "python3 main.py linkedin screenshot --company Google --role \"ML Engineer\" --use-vision",
            "python3 main.py linkedin screenshot --company Stripe --pages 5 --send --max-sends 15",
            "python3 main.py linkedin screenshot --url \"https://www.linkedin.com/search/results/people/?...\" --send",
            "python3 main.py linkedin screenshot --company Microsoft --start-page 2 --send   # resume page 2",
            "python3 main.py linkedin screenshot --company Meta --send --force-send --no-profile-vision",
        ),
    ),
    "connect": LinkedInCommand(
        "linkedin.connect_outreach",
        "linkedin_connect_outreach",
        "Connection requests + ChatGPT notes (≤250 chars)",
        "People search by company and job title; vision reads screenshots and drafts "
        "a short connect note; optional send in browser.",
        (
            "python3 main.py linkedin connect --company Stripe --position \"Talent Recruiter\" --pages 3 --use-vision",
            "python3 main.py linkedin connect --company Microsoft --position \"Technical Recruiter\" --use-vision --send",
            "python3 main.py linkedin connect --company Airbnb --position \"Recruiter\" --pages 5 --send --max-connects 25",
            "python3 main.py linkedin connect --company Stripe --position \"Recruiter\" --url \"<paste People search URL>\" --send",
        ),
    ),
    "dom": LinkedInCommand(
        "linkedin.dom_outreach",
        "linkedin_dom_outreach",
        "DOM card-by-card outreach (no screenshots)",
        "Walks search result cards in the browser without screenshots. Includes legacy "
        "recruiter follow-up mode (job-seeking tone, different from reengage).",
        (
            "python3 main.py linkedin dom --company Microsoft --pages 3",
            "python3 main.py linkedin dom --company Google --role \"Software Engineering\" --dry-run",
            "python3 main.py linkedin dom --company Stripe --pages 5 --force",
            "python3 main.py linkedin dom --follow-up-only   # no-reply follow-ups from CSV log",
        ),
    ),
    "msgs": LinkedInCommand(
        "linkedin.screenshot_outreach",
        "linkedin_screenshot_msgs",
        "Alias for screenshot",
        "Same as `linkedin screenshot` (legacy entry name).",
        ("python3 main.py linkedin msgs --company Microsoft --pages 2 --use-vision",),
    ),
    "outreach": LinkedInCommand(
        "linkedin.dom_outreach",
        "linkedin_outreach",
        "Alias for dom",
        "Same as `linkedin dom` (legacy entry name).",
        ("python3 main.py linkedin outreach --company Microsoft --pages 3",),
    ),
}

EMAIL_EXAMPLES = (
    ("Preview templates (no browser)", "python3 main.py email --preview --rows 5"),
    ("Send all rows in job_applications.csv", "python3 main.py email"),
    ("Legacy: extract names from LinkedIn search", "python3 main.py email --extract-names"),
    ("Legacy: send connection requests", "python3 main.py email --linkedin-connections"),
    ("Legacy: extract + connect in one session", "python3 main.py email --linkedin-connections --extract-names"),
    ("Legacy: message 1st-degree connections", "python3 main.py email --linkedin-messages"),
)

SETUP_LINES = (
    "  variables.env     Gmail, LinkedIn, OPENAI_API_KEY, LINKEDIN_OUTREACH_SEARCH_URL",
    "  config/settings.py   pacing, caps, REENGAGE_*, OUTREACH_* defaults",
    "  data/job_applications.csv   email recipients",
    "  pip install playwright && playwright install chromium   (LinkedIn)",
)


class MailerHelpFormatter(argparse.RawDescriptionHelpFormatter):
    def __init__(self, prog: str) -> None:
        super().__init__(prog, max_help_position=34, width=100)


def _section(title: str, lines: list[str]) -> None:
    print(f"\n{title}")
    print("-" * len(title))
    for line in lines:
        print(f"  {line}" if not line.startswith("  ") else line)


def _print_examples_block(title: str, items: tuple[tuple[str, str], ...] | tuple[str, ...]) -> None:
    print(f"\n{title}")
    print("-" * len(title))
    if items and isinstance(items[0], tuple):
        for label, cmd in items:  # type: ignore[misc]
            print(f"  {label}")
            print(f"    {cmd}\n")
    else:
        for cmd in items:  # type: ignore[union-attr]
            print(f"  {cmd}")


def _print_root_guide() -> None:
    _section("Setup (first time)", list(SETUP_LINES))
    _print_examples_block("Email examples", EMAIL_EXAMPLES)
    _section(
        "LinkedIn examples (Playwright)",
        [LINKEDIN_COMMANDS[n].examples[0] for n in ("screenshot", "connect", "reengage", "dom")],
    )
    print("\nMore examples per workflow")
    print("----------------------")
    print("  python3 main.py linkedin              # all subcommands + examples")
    print("  python3 main.py linkedin reengage --help   # examples + every flag")
    print("  python3 main.py help linkedin screenshot     # same as --help")


def _print_command_examples(command: str) -> None:
    spec = LINKEDIN_COMMANDS.get(command)
    if not spec:
        return
    print(f"\n{spec.summary}")
    print(spec.detail)
    _section(f"Examples — linkedin {command}", list(spec.examples))
    print("Flags (full list below)")
    print("-------------------")


def _print_linkedin_overview() -> None:
    print("\nLinkedIn workflows")
    print("------------------")
    for name in ("reengage", "screenshot", "connect", "dom", "msgs", "outreach"):
        spec = LINKEDIN_COMMANDS[name]
        print(f"\n  {name}")
        print(f"    {spec.summary}")
        for ex in spec.examples[:3]:
            print(f"    {ex}")
        if len(spec.examples) > 3:
            print(f"    ... +{len(spec.examples) - 3} more in: python3 main.py linkedin {name} --help")
    print("\nTip: paste your People search URL into variables.env as LINKEDIN_OUTREACH_SEARCH_URL")


def _normalize_argv(argv: list[str]) -> list[str]:
    out: list[str] = []
    for arg in argv:
        if arg == "help":
            out.append("--help")
        else:
            out.append(arg)
    return out


def _run_email(argv: list[str]) -> None:
    from bootstrap_runtime import ensure_runtime_deps

    ensure_runtime_deps()
    sys.argv = ["send_email", *argv]
    runpy.run_path(str(ROOT / "cli/email/send_email.py"), run_name="__main__")


def _run_professor(argv: list[str]) -> None:
    from bootstrap_runtime import ensure_runtime_deps

    ensure_runtime_deps()
    sys.argv = ["send_professor", *argv]
    runpy.run_path(str(ROOT / "cli/email/send_professor.py"), run_name="__main__")


def _show_professor_help() -> None:
    print("professor — Gmail UI: send personalized professor outreach from a YAML\n")
    print("YAML schema: outreach/SCHEMA.md")
    print("One YAML per school, e.g. outreach/professors/MIT.yaml\n")
    print("Examples:")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --preview --rows 2")
    print("  python3 main.py professor --yaml outreach/professors/Stanford.yaml --tier 1")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --prof 'Tim Kraska'")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --rows 4")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --dry-run")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --force")
    print("\nAll flags")
    print("--------")
    _run_professor(["--help"])


def _run_linkedin(command: str, argv: list[str]) -> None:
    from bootstrap_runtime import ensure_runtime_deps
    import importlib

    spec = LINKEDIN_COMMANDS.get(command)
    if not spec:
        print(f"Unknown linkedin subcommand: {command}")
        print("Available:", ", ".join(sorted(LINKEDIN_COMMANDS)))
        sys.exit(2)

    ensure_runtime_deps()
    sys.argv = [spec.legacy_argv0, *argv]
    mod = importlib.import_module(spec.module)
    entry: Callable[[], None] = getattr(mod, "main")
    entry()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 main.py",
        description="Mailer — automate Gmail job applications and LinkedIn outreach.",
        formatter_class=MailerHelpFormatter,
        epilog=textwrap.dedent("""
            Run `python3 main.py` with no args to see this help.
            Detailed examples print below when you use --help or help.
        """),
        add_help=True,
    )
    sub = parser.add_subparsers(
        dest="command",
        title="commands",
        metavar="{email,professor,linkedin}",
        required=False,
    )

    sub.add_parser(
        "email",
        help="Gmail applications + legacy Selenium LinkedIn flags",
        description="Send from data/job_applications.csv. Use --preview before sending.",
        formatter_class=MailerHelpFormatter,
    ).add_argument("extra", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)

    sub.add_parser(
        "professor",
        help="Gmail UI: send personalized professor outreach from a YAML",
        description="Reads outreach/professors/<school>.yaml, renders the 8-section email per prof, "
                    "and sends via the same Gmail-UI automation as `email`. Use --preview first. "
                    "Reuses cli.email.send_email.{login_gmail, open_gmail_inbox, send_email_via_gmail_ui}.",
        formatter_class=MailerHelpFormatter,
    ).add_argument("extra", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)

    linkedin_parser = sub.add_parser(
        "linkedin",
        help="Playwright: screenshot, connect, reengage, dom",
        description="Pick a subcommand. Each has detailed examples under --help.",
        formatter_class=MailerHelpFormatter,
    )
    li_sub = linkedin_parser.add_subparsers(
        dest="linkedin_command",
        title="subcommands",
        metavar="SUBCOMMAND",
        required=False,
    )
    for name, spec in sorted(LINKEDIN_COMMANDS.items()):
        li_sub.add_parser(
            name,
            help=spec.summary,
            description=spec.detail,
            formatter_class=MailerHelpFormatter,
        ).add_argument("extra", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)

    parser._linkedin_parser = linkedin_parser  # type: ignore[attr-defined]
    return parser


def _show_root_help() -> None:
    build_parser().print_help()
    _print_root_guide()


def _show_email_help() -> None:
    print("email — Gmail job applications\n")
    _print_examples_block("Examples", EMAIL_EXAMPLES)
    print("\nAll flags")
    print("--------")
    _run_email(["--help"])


def _show_professor_help_inline() -> None:
    """Called when user runs `python3 main.py professor` with no args."""
    print("professor — Gmail UI: send personalized professor outreach from a YAML\n")
    print("YAML schema: outreach/SCHEMA.md")
    print("One YAML per school, e.g. outreach/professors/MIT.yaml\n")
    print("Examples:")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --preview --rows 2")
    print("  python3 main.py professor --yaml outreach/professors/Stanford.yaml --tier 1")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --prof 'Tim Kraska'")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --rows 4")
    print("  python3 main.py professor --yaml outreach/professors/MIT.yaml --dry-run")
    print()
    print("Run with --help to see all flags.")


def _show_linkedin_help() -> None:
    build_parser()._linkedin_parser.print_help()  # type: ignore[attr-defined]
    _print_linkedin_overview()


def _show_linkedin_command_help(command: str) -> None:
    _print_command_examples(command)
    _run_linkedin(command, ["--help"])


def main() -> None:
    raw = sys.argv[1:]
    if not raw:
        _show_root_help()
        sys.exit(2)

    if raw[0] == "help":
        if len(raw) >= 3 and raw[1] == "linkedin" and raw[2] in LINKEDIN_COMMANDS:
            _show_linkedin_command_help(raw[2])
            return
        if len(raw) >= 2 and raw[1] == "email":
            _show_email_help()
            return
        if len(raw) >= 2 and raw[1] == "professor":
            _show_professor_help()
            return
        if len(raw) >= 2 and raw[1] == "linkedin":
            _show_linkedin_help()
            return
        _show_root_help()
        sys.exit(0)

    argv = _normalize_argv(raw)
    parser = build_parser()

    if len(argv) >= 2 and argv[0] == "linkedin" and argv[1] in LINKEDIN_COMMANDS:
        if not argv[2:] or argv[2] in ("--help", "-h"):
            _show_linkedin_command_help(argv[1])
            return
        _run_linkedin(argv[1], argv[2:])
        return

    if argv[0] == "email":
        if argv[1:] and argv[1] in ("--help", "-h"):
            _show_email_help()
            return
        _run_email(argv[1:])
        return

    if argv[0] == "professor":
        if not argv[1:]:
            _show_professor_help_inline()
            return
        if argv[1] in ("--help", "-h"):
            _show_professor_help()
            return
        _run_professor(argv[1:])
        return

    if argv[0] in ("--help", "-h"):
        _show_root_help()
        sys.exit(0)

    args, unknown = parser.parse_known_args(argv)

    if args.command is None:
        _show_root_help()
        sys.exit(2)

    if args.command == "email":
        rest = list(getattr(args, "extra", [])) + unknown
        if rest and rest[0] in ("--help", "-h"):
            _show_email_help()
            return
        _run_email(rest)
        return

    if args.command == "professor":
        rest = list(getattr(args, "extra", [])) + unknown
        if not rest:
            _show_professor_help_inline()
            return
        if rest[0] in ("--help", "-h"):
            _show_professor_help()
            return
        _run_professor(rest)
        return

    if args.command == "linkedin":
        cmd = getattr(args, "linkedin_command", None)
        if cmd is None:
            _show_linkedin_help()
            sys.exit(0)
        rest = list(getattr(args, "extra", [])) + unknown
        if not rest or rest[0] in ("--help", "-h"):
            _show_linkedin_command_help(cmd)
            return
        _run_linkedin(cmd, rest)
        return

    _show_root_help()
    sys.exit(2)


if __name__ == "__main__":
    main()
