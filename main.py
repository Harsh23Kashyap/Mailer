#!/usr/bin/env python3
"""
Mailer — single entry point for email and LinkedIn automation.

Examples:
  python3 main.py email --preview --rows 3
  python3 main.py email
  python3 main.py linkedin screenshot --company Microsoft --pages 3 --send
  python3 main.py linkedin connect --company Stripe --position "Recruiter" --use-vision --send
  python3 main.py linkedin dom --company Microsoft --pages 3
  python3 main.py linkedin reengage --dry-run
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LINKEDIN_COMMANDS: dict[str, tuple[str, str]] = {
    # command -> (module path under linkedin package, legacy argv[0] name)
    "reengage": ("linkedin.reengage_outreach", "linkedin_reengage"),
    "screenshot": ("linkedin.screenshot_outreach", "linkedin_screenshot_outreach"),
    "dom": ("linkedin.dom_outreach", "linkedin_dom_outreach"),
    "connect": ("linkedin.connect_outreach", "linkedin_connect_outreach"),
    "msgs": ("linkedin.screenshot_outreach", "linkedin_screenshot_msgs"),
    "outreach": ("linkedin.dom_outreach", "linkedin_outreach"),
}


def _usage() -> None:
    print(__doc__)
    print("Commands:")
    print("  email              Gmail job applications (same flags as send_email.py)")
    print("  linkedin reengage  Ghosted inbox re-engagement")
    print("  linkedin screenshot  Screenshot search outreach")
    print("  linkedin connect   Connection requests + notes")
    print("  linkedin dom       DOM card outreach")
    print("  linkedin msgs      Alias for screenshot (legacy linkedin_screenshot_msgs)")
    print("  linkedin outreach  Alias for dom (legacy linkedin_outreach)")


def _run_email(argv: list[str]) -> None:
    from bootstrap_runtime import ensure_runtime_deps

    ensure_runtime_deps()
    sys.argv = ["send_email", *argv]
    runpy.run_path(str(ROOT / "cli/email/send_email.py"), run_name="__main__")


def _run_linkedin(command: str, argv: list[str]) -> None:
    from bootstrap_runtime import ensure_runtime_deps
    import importlib

    if command not in LINKEDIN_COMMANDS:
        print(f"Unknown linkedin command: {command}")
        print("Available:", ", ".join(sorted(LINKEDIN_COMMANDS)))
        sys.exit(2)

    ensure_runtime_deps()
    module_name, legacy_name = LINKEDIN_COMMANDS[command]
    sys.argv = [legacy_name, *argv]
    mod = importlib.import_module(module_name)
    entry: Callable[[], None] = getattr(mod, "main")
    entry()


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        _usage()
        sys.exit(0 if args and args[0] == "help" else 2)

    top = args[0].lower()
    rest = args[1:]

    if top == "email":
        _run_email(rest)
        return

    if top == "linkedin":
        if not rest:
            print("linkedin requires a subcommand:", ", ".join(sorted(LINKEDIN_COMMANDS)))
            sys.exit(2)
        _run_linkedin(rest[0].lower(), rest[1:])
        return

    print(f"Unknown command: {top}")
    _usage()
    sys.exit(2)


if __name__ == "__main__":
    main()
