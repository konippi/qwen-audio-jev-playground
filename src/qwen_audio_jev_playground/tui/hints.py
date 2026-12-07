"""The next step for your voice, one sentence and its tone for each state it can be in."""

from enum import Enum, StrEnum
from string.templatelib import Template

from qwen_audio_jev_playground.tui.actions import Action, key

TALK = key(Action.TALK)
CANCEL = key(Action.CANCEL)


class Tone(StrEnum):
    """How urgent a hint is, which names the CSS class that colours it."""

    MUTED = "muted"
    LIVE = "live"
    WARNING = "warning"
    ALERT = "alert"


class Hint(Enum):
    """What to do with your voice, in the tone of the state it is in."""

    START = (t"Hold {TALK} to talk · tap to start", Tone.MUTED)
    DECIDING = (t"Keep holding…", Tone.LIVE)
    HOLDING = (t"Release {TALK} to send", Tone.LIVE)
    LOCKED = (t"Tap {TALK} to send · {CANCEL} cancels", Tone.LIVE)
    ANSWERING = (t"Hold {TALK} to talk once answered", Tone.MUTED)
    KEPT = (t"Kept until the model is ready · {CANCEL} drops it", Tone.WARNING)
    DEAF = (
        t"Microphone stopped · press {key(Action.PICK_MICROPHONE)} to choose another",
        Tone.ALERT,
    )

    def __init__(self, text: Template, tone: Tone) -> None:
        self.text = text
        self.tone = tone
