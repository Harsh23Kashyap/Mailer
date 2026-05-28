"""
Project configuration: settings.py (behavior), environment.py (paths, env, pacing).
Templates: config/templates/
"""

from . import environment
from . import settings

# Backward-compatible aliases for older imports
config = settings
constant_p2 = environment

__all__ = ["settings", "environment", "config", "constant_p2"]
