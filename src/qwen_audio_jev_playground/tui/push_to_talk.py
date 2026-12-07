"""Tap the talk key to start and stop, or hold it to talk, timed by its release or its repeats."""

import math
from enum import Enum, auto

from qwen_audio_jev_playground.keyboard import MAX_DELAY_S, KeyRepeat

MARGIN_S = 0.15  # Terminal and event loop delay on top of a repeat
MISSED_REPEATS = 3  # Repeats missed in a row before the key counts as released
MIN_RELEASE_GAP_S = 0.2
MAX_RELEASE_GAP_S = 0.4
MIN_TAP_WINDOW_S = 0.4
MAX_TAP_WINDOW_S = MAX_DELAY_S + MARGIN_S  # Beyond it the key does not repeat
MIN_HOLD_S = 0.4  # A press at least this long is a hold, not a tap


class TalkState(Enum):
    """How the talk key is being used."""

    IDLE = auto()
    DECIDING = auto()  # Recording, until the key repeats or its first repeat is overdue
    HOLDING = auto()  # Recording, until the repeats stop
    LOCKED = auto()  # Recording, until the next tap


class Effect(Enum):
    """What the recording should do."""

    START = auto()
    SEND = auto()


def release_gap(repeat: KeyRepeat) -> float:
    """How long without a repeat means the key was released."""
    gap = _clamp(MISSED_REPEATS * repeat.interval, MIN_RELEASE_GAP_S, MAX_RELEASE_GAP_S)
    return max(gap, repeat.interval + MARGIN_S)


def tap_window(repeat: KeyRepeat) -> float:
    """How long to wait for the first repeat before calling a press a tap."""
    return _clamp(repeat.delay + MARGIN_S, MIN_TAP_WINDOW_S, MAX_TAP_WINDOW_S)


def _clamp(value: float, low: float, high: float) -> float:
    """`value`, or the bound it is beyond."""
    return min(max(value, low), high)


class PushToTalk:
    """Tells taps from holds by when the key comes up, inferred from its repeats until reported."""

    def __init__(self, repeat: KeyRepeat) -> None:
        self.repeat = repeat
        self.state = TalkState.IDLE
        self.exact = False
        self._started = -math.inf
        self._last = -math.inf
        self._fresh = False
        self._down = False

    def press(self, t: float, *, can_start: bool) -> Effect | None:
        """Handle a press at `t`, starting a recording only if `can_start`."""
        settled = self.tick(t)
        if self.exact:
            self._fresh = not self._down or t - self._last > tap_window(self.repeat)
        else:
            window = tap_window(self.repeat) if self._fresh else release_gap(self.repeat)
            self._fresh = t - self._last > window
        self._last = t
        self._down = True
        if settled is not None:
            return settled
        match self.state:
            case TalkState.IDLE if self._fresh and can_start:
                self.state = TalkState.DECIDING
                self._started = t
                return Effect.START
            case TalkState.DECIDING if not self._fresh:
                self.state = TalkState.HOLDING
            case TalkState.LOCKED if self._fresh:
                self.state = TalkState.IDLE
                return Effect.SEND
        return None

    def tap(self, t: float, *, can_start: bool) -> Effect | None:
        """Start a recording that the next tap sends, or send the one in progress, at `t`."""
        if self.state is not TalkState.IDLE:
            self.state = TalkState.IDLE
            return Effect.SEND
        if not can_start:
            return None
        self.state = TalkState.LOCKED
        self._started = t
        return Effect.START

    def release(self, t: float) -> Effect | None:
        """Handle the key coming up at `t`, which only terminals with the kitty protocol report."""
        self.exact = True
        self._down = False
        if self.state in (TalkState.DECIDING, TalkState.HOLDING):
            return self._end(t)
        return None

    @property
    def due(self) -> float | None:
        """When to tick next, if a repeat is awaited that would tell a tap from a hold."""
        if self.exact:
            return None
        match self.state:
            case TalkState.DECIDING:
                return self._last + tap_window(self.repeat)
            case TalkState.HOLDING:
                return self._last + release_gap(self.repeat)
            case _:
                return None

    def tick(self, t: float) -> Effect | None:
        """Lock a press whose first repeat is overdue, and end a hold whose repeats stopped."""
        due = self.due
        if due is None or t <= due:
            return None
        if self.state is TalkState.DECIDING:
            self.state = TalkState.LOCKED
            return None
        return self._end(self._last + self.repeat.interval)

    def _end(self, released: float) -> Effect | None:
        """Send a press released at `released` if it was a hold, or else keep recording."""
        if released - self._started >= MIN_HOLD_S:
            self.state = TalkState.IDLE
            return Effect.SEND
        self.state = TalkState.LOCKED
        return None

    def cancel(self) -> None:
        """Drop the recording, still ignoring the repeats of a key that is held."""
        self.state = TalkState.IDLE
