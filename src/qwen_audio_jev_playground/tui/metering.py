"""How a level meter moves, rising at once, falling slowly and holding its peak."""

from dataclasses import dataclass

from qwen_audio_jev_playground.pcm import CHUNK_MS, FLOOR_DB

RELEASE_DB_PER_S = 24  # How fast the meter falls once the sound stops
PEAK_HOLD_MS = 1500  # How long the peak stays marked before it falls
FALL_PER_CHUNK = RELEASE_DB_PER_S * CHUNK_MS / 1000 / -FLOOR_DB  # Level lost per chunk


@dataclass(frozen=True, slots=True)
class Reading:
    """What a meter shows, which is silence until it hears a chunk."""

    level: float = 0.0
    peak: float = 0.0
    held: int = 0  # Chunks since the peak

    def after(self, level: float) -> Reading:
        """The reading once a chunk as loud as `level` is heard."""
        shown = max(level, self.level - FALL_PER_CHUNK)
        if level >= self.peak:
            return Reading(shown, level)
        held = self.held + 1
        peak = (
            max(shown, self.peak - FALL_PER_CHUNK) if held * CHUNK_MS >= PEAK_HOLD_MS else self.peak
        )
        return Reading(shown, peak, held)
