"""Re-run script with a Python that has project deps (playwright, dotenv)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def ensure_runtime_deps() -> None:
    """If playwright is missing, re-exec with python3.11 / project .venv when available."""
    try:
        import playwright  # noqa: F401
        import dotenv  # noqa: F401
        return
    except ModuleNotFoundError:
        pass

    mailer_root = Path(__file__).resolve().parent
    venv_py = mailer_root / ".venv" / "bin" / "python"
    if venv_py.is_file() and Path(sys.executable).resolve() != venv_py.resolve():
        os.execv(str(venv_py), [str(venv_py), *sys.argv])

    for name in ("python3.11", "python3.12", "python3.10"):
        exe = shutil.which(name)
        if not exe or Path(exe).resolve() == Path(sys.executable).resolve():
            continue
        check = subprocess.run(
            [exe, "-c", "import playwright, dotenv"],
            capture_output=True,
        )
        if check.returncode == 0:
            os.execv(exe, [exe, *sys.argv])

    print(
        "Missing dependencies for this Python.\n"
        f"  Current: {sys.executable} ({sys.version.split()[0]})\n"
        "  Fix:\n"
        "    pip3 install -r requirements.txt\n"
        "    playwright install chromium\n"
        "  Or run with:\n"
        "    python3.11 linkedin_screenshot_outreach.py ...",
        file=sys.stderr,
    )
    sys.exit(1)
