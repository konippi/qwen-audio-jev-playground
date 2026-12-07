"""Results that workers send from their threads to the screen."""

from dataclasses import dataclass

from textual.message import Message

from qwen_audio_jev_playground.answers import Verdict
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.tui.turns import Ask


class Ready(Message):
    """The session can answer."""


@dataclass
class LoadFailed(Message):
    """The model could not be loaded, which ends the app."""

    error: PlaygroundError


@dataclass
class Heard(Message):
    """The microphone reached a new level."""

    level: float


@dataclass
class Answered(Message):
    """The session answered what was asked."""

    ask: Ask
    verdict: Verdict


@dataclass
class MicrophoneFailed(Message):
    """The microphone stopped, which only disables recording until another is chosen."""

    error: PlaygroundError


@dataclass
class PlayFailed(Message):
    """A clip could not be played."""

    error: PlaygroundError


@dataclass
class Failed(Message):
    """Answering what was asked went wrong."""

    ask: Ask
    error: PlaygroundError


type Result = Ready | LoadFailed | Heard | MicrophoneFailed | PlayFailed | Answered | Failed
