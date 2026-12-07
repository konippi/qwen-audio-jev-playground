"""What the UI needs from the model, the microphone and the speakers."""

from collections.abc import Callable, Generator
from pathlib import Path
from typing import Protocol

from qwen_audio_jev_playground.answers import Verdict
from qwen_audio_jev_playground.tasks import Request


class Session(Protocol):
    """Runs the model, like `session.InferenceSession`."""

    def start(self) -> None:
        """Get ready to answer."""

    def answer(self, request: Request, pcm: bytes) -> Verdict:
        """The verdict on `pcm` for the question in `request`."""

    def answer_clip(self, request: Request, clip: str) -> Verdict:
        """The verdict on the example `clip` for the question in `request`."""


class Microphone(Protocol):
    """Captures audio, like `microphone.Microphone`."""

    def levels(self) -> Generator[float]:
        """The loudness of each chunk until closed."""

    def record(self) -> None:
        """Start keeping audio."""

    def stop(self) -> bytes:
        """Stop keeping audio and return what was kept."""

    def close(self) -> None:
        """Stop capturing."""


class Speaker(Protocol):
    """Plays clips, like `speaker.Speaker`."""

    def play(self, path: Path) -> None:
        """Play `path` in the background, stopping whatever was playing."""

    def stop(self) -> None:
        """Stop playing."""


type OpenMicrophone = Callable[[str | None], Microphone]
