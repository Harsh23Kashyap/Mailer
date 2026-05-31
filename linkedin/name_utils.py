"""Match abbreviated LinkedIn search names to full names on result cards."""

from __future__ import annotations


def name_is_blocked(name: str, blocked: list[str] | None = None) -> tuple[bool, str]:
    """
    True if `name` matches a blocked first name or substring (e.g. noor, harshit).
    Does not match bare 'harsh' — use full blocked tokens from config.
    """
    if blocked is None:
        from config import environment as p2
        from config import settings as config

        env_names = getattr(p2, "LINKEDIN_OUTREACH_SKIP_NAMES", None)
        if env_names is not None:
            blocked = env_names
        else:
            blocked = getattr(config, "LINKEDIN_OUTREACH_SKIP_NAMES", None) or []
    n = (name or "").strip().lower()
    if not n or not blocked:
        return False, ""

    parts = [p.strip(".,()") for p in n.replace(".", " ").split() if p.strip(".,()")]
    padded = f" {n} "
    for pattern in blocked:
        p = (pattern or "").strip().lower()
        if not p:
            continue
        if n == p or (parts and parts[0] == p):
            return True, f"Blocked name ({pattern})"
        if len(p) >= 4 and f" {p} " in padded:
            return True, f"Blocked name ({pattern})"
    return False, ""


def names_match_for_profile(display_name: str, target: str) -> bool:
    """
    True if `target` (e.g. 'Charlotte M.') refers to the same person as `display_name`
    on a search card (e.g. 'Charlotte Mackenzie').
    """
    d = (display_name or "").strip().lower()
    t = (target or "").strip().lower()
    if not d or not t:
        return False
    if d == t:
        return True
    if t in d or d.startswith(t.rstrip(".")):
        return True

    dp = [p for p in d.replace(".", " ").split() if p]
    tp = [p for p in t.replace(".", " ").split() if p]
    if not tp or not dp or tp[0] != dp[0]:
        return False
    if len(tp) == 1:
        return True

    tlast = tp[-1]
    dlast = dp[-1]
    if len(tlast) == 1:
        return dlast.startswith(tlast)
    return tlast == dlast or dlast.startswith(tlast)
