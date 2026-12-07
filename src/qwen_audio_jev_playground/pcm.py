"""The 16 kHz mono PCM16 audio that the model hears."""

import array
import math
import wave
from pathlib import Path

SAMPLE_RATE = 16000
BYTES_PER_SAMPLE = 2
SAMPLE_FORMAT = "int16"
FULL_SCALE = 2**15
BYTES_PER_MS = SAMPLE_RATE * BYTES_PER_SAMPLE // 1000
CHUNK_MS = 50
MIN_TAKE_MS = 500  # Shorter takes are accidental
FLOOR_DB = -60
CHANNELS = 1  # Mono, as the model hears it


def level(pcm: bytes) -> float:
    """The loudness of `pcm` from 0 at FLOOR_DB or below to 1 at full scale."""
    samples = _samples(pcm)
    if not samples:
        return 0.0
    rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples))
    return max(1 - _dbfs(rms) / FLOOR_DB, 0.0)


def is_heard(pcm: bytes) -> bool:
    """Whether `pcm` is long and loud enough to be worth answering."""
    long_enough = len(pcm) >= MIN_TAKE_MS * BYTES_PER_MS
    return long_enough and _dbfs(max(map(abs, _samples(pcm)))) >= FLOOR_DB


def write_wav(path: Path, pcm: bytes) -> None:
    """Save `pcm` as a 16 kHz mono WAV at `path`."""
    with wave.open(str(path), "wb") as out:
        out.setnchannels(CHANNELS)
        out.setsampwidth(BYTES_PER_SAMPLE)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(_samples(pcm))


def _samples(pcm: bytes) -> array.array[int]:
    """The whole PCM16 samples in `pcm`."""
    return array.array("h", pcm[: len(pcm) - len(pcm) % BYTES_PER_SAMPLE])


def _dbfs(amplitude: float) -> float:
    """`amplitude` in decibels relative to full scale."""
    return 20 * math.log10(amplitude / FULL_SCALE) if amplitude else -math.inf
