"""Recording from the microphone."""

import queue
import threading
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from typing import Self

lazy import sounddevice

from qwen_audio_jev_playground import pcm
from qwen_audio_jev_playground.exceptions import PlaygroundError

CHUNK_FRAMES = pcm.SAMPLE_RATE * pcm.CHUNK_MS // 1000
LATENCY = "low"  # So a take ends with what was said last, not a buffer behind
STALL_TIMEOUT_S = 2  # A microphone that sends nothing for this long has stopped
ADVICE = "Check the microphone and that the terminal may use it."

type Hear = Callable[[bytes], object]
type Capture = Callable[[str | None, Hear], AbstractContextManager[object]]


def require() -> None:
    """Fail early unless the audio library loads, which it does wherever its wheel bundles it."""
    try:
        sounddevice.query_devices()
    except OSError as exc:
        raise PlaygroundError(f"The audio library did not load: {exc}") from exc


def devices() -> list[str]:
    """The names of the microphones, in the system's order."""
    return list(_inputs())


def label(device: str | None) -> str:
    """What the playground calls `device`, or the system's choice when there is none."""
    return "System default" if device is None else device


def resolve(device: str | None, names: list[str]) -> str | None:
    """The name of `device`, given as a name or an index into `names`, or none as given."""
    if device is None or device in names:
        return device
    if device.isdecimal() and int(device) < len(names):
        return names[int(device)]
    raise PlaygroundError(f"No microphone {device!r}. Choose from {', '.join(names) or 'none'}.")


@contextmanager
def capture(device: str | None, hear: Hear) -> Generator[None]:
    """Hand each chunk of 16 kHz mono PCM16 from `device`, or the system's, to `hear` until left."""
    try:
        with sounddevice.RawInputStream(
            samplerate=pcm.SAMPLE_RATE,
            blocksize=CHUNK_FRAMES,
            device=_index(device),
            channels=pcm.CHANNELS,
            dtype=pcm.SAMPLE_FORMAT,
            latency=LATENCY,
            callback=lambda chunk, *_: hear(bytes(chunk)),
        ):
            yield
    except sounddevice.PortAudioError as exc:
        raise PlaygroundError(f"The microphone could not be opened: {exc}\n{ADVICE}") from exc


class Microphone:
    """A capture from a device that keeps audio only between `record` and `stop`."""

    def __init__(self, device: str | None, source: Capture = capture) -> None:
        """Prepare to capture from `device`, or the system's, which `levels` opens with `source`."""
        self._device = device
        self._source = source
        self._chunks: queue.Queue[bytes | None] = queue.Queue()
        self._lock = threading.Lock()
        self._kept: bytearray | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def levels(self) -> Generator[float]:
        """The loudness of each chunk until closed."""
        try:
            with self._source(self._device, self._chunks.put):
                while (chunk := self._chunks.get(timeout=STALL_TIMEOUT_S)) is not None:
                    with self._lock:
                        if self._kept is not None:
                            self._kept += chunk
                    yield pcm.level(chunk)
        except queue.Empty:
            raise PlaygroundError(f"The microphone stopped. {ADVICE}") from None

    def record(self) -> None:
        """Start keeping audio."""
        with self._lock:
            self._kept = bytearray()

    def stop(self) -> bytes:
        """Stop keeping audio and return what was kept."""
        with self._lock:
            kept = bytes(self._kept or b"")
            self._kept = None
        return kept

    def close(self) -> None:
        """Stop the capture."""
        self._chunks.put(None)


def _inputs() -> dict[str, int]:
    """The index of each device that can record, by name."""
    listed = enumerate(sounddevice.query_devices())
    return {device["name"]: index for index, device in listed if device["max_input_channels"] > 0}


def _index(device: str | None) -> int | None:
    """The index of `device` among all audio devices, or none for the system's choice."""
    if device is None:
        return None
    if (index := _inputs().get(device)) is None:
        raise PlaygroundError(f"The microphone {device!r} is gone. Choose another.")
    return index
