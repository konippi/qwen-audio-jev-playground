"""Plays example clips through the speakers."""

import threading
import wave
from collections.abc import Callable
from pathlib import Path

lazy import sounddevice

from qwen_audio_jev_playground import pcm
from qwen_audio_jev_playground.exceptions import PlaygroundError


class Speaker:
    """Plays one clip at a time."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._playing: sounddevice.RawOutputStream | None = None

    def play(self, path: Path) -> None:
        """Play `path` in the background, stopping whatever was playing."""
        with self._lock:
            self._stop()
            self._playing = _start(path)

    def stop(self) -> None:
        """Stop playing, if anything is."""
        with self._lock:
            self._stop()

    def _stop(self) -> None:
        """Cut off the clip that is playing, if any."""
        if self._playing is not None:
            self._playing.abort()
            self._playing.close()
            self._playing = None


def _start(path: Path) -> sounddevice.RawOutputStream:
    """A stream that is playing `path`."""
    try:
        with wave.open(str(path)) as clip:
            if clip.getsampwidth() != pcm.BYTES_PER_SAMPLE:
                raise wave.Error("not 16 bit PCM")
            playing = sounddevice.RawOutputStream(
                samplerate=clip.getframerate(),
                channels=clip.getnchannels(),
                dtype=pcm.SAMPLE_FORMAT,
                callback=_feed(clip.readframes(clip.getnframes())),
            )
        playing.start()
    except (OSError, EOFError, wave.Error, sounddevice.PortAudioError) as exc:
        raise PlaygroundError(
            f"Could not play {path.name}: {str(exc) or type(exc).__name__}"
        ) from exc
    return playing


def _feed(sound: bytes) -> Callable[..., None]:
    """A stream callback that hands over `sound` block by block, then silence, and stops."""
    left = memoryview(sound)

    def feed(block: bytearray, *_: object) -> None:
        nonlocal left
        chunk, left = left[: len(block)], left[len(block) :]
        block[: len(chunk)] = chunk
        if len(chunk) < len(block):
            block[len(chunk) :] = bytes(len(block) - len(chunk))
            raise sounddevice.CallbackStop

    return feed
