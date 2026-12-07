"""How fast a held key repeats, as the system is set."""

import subprocess
from dataclasses import dataclass

TICK_S = 0.015  # macOS stores its key repeat settings in 15 ms ticks
DEFAULT_DELAY_TICKS = 25  # The macOS default when unset, which Apple does not document
DEFAULT_INTERVAL_TICKS = 6  # The macOS default when unset, which Apple does not document
MAX_DELAY_S = 120 * TICK_S  # The longest delay that System Settings offers
DEFAULTS_TIMEOUT_S = 5  # For macOS defaults to read a setting


@dataclass(frozen=True, slots=True)
class KeyRepeat:
    """When a held key first repeats and how often after that, in seconds."""

    delay: float = DEFAULT_DELAY_TICKS * TICK_S
    interval: float = DEFAULT_INTERVAL_TICKS * TICK_S


def read_key_repeat() -> KeyRepeat:
    """The macOS key repeat settings, or the defaults where they are unset or unavailable."""
    default = KeyRepeat()
    return KeyRepeat(
        _setting("InitialKeyRepeat", default.delay), _setting("KeyRepeat", default.interval)
    )


def _setting(name: str, default: float) -> float:
    """A global macOS key repeat setting in seconds."""
    argv = ["defaults", "read", "-g", name]
    try:
        ticks = subprocess.run(
            argv, capture_output=True, text=True, timeout=DEFAULTS_TIMEOUT_S, check=False
        ).stdout
    except OSError, subprocess.TimeoutExpired:
        return default
    return int(ticks) * TICK_S if ticks.strip().isdecimal() else default
