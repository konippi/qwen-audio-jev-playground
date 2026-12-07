"""Which actions the playground allows and what it tells the user, without any UI."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum, auto

from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.tasks import Summary
from qwen_audio_jev_playground.tui.actions import Action, key
from qwen_audio_jev_playground.tui.hints import Hint
from qwen_audio_jev_playground.tui.push_to_talk import TalkState


class Phase(Enum):
    """What the user is doing, which the model loading in the background does not block."""

    IDLE = auto()
    RECORDING = auto()
    ANSWERING = auto()


BUSY_PHASES = frozenset({Phase.RECORDING, Phase.ANSWERING})
HIDDEN_ACTIONS = frozenset(  # What the footer hides rather than greys out when it cannot run
    {Action.CANCEL, Action.HOME, Action.LISTEN, Action.EDIT_QUESTION}
)
KIND_LABELS = {Kind.CHOICE: "Choice", Kind.NOUL: "Yes or no", Kind.SCORE: "Score"}
OWN_HEADING = "Your questions"  # The heading above them all
GROUP_HINTS = {OWN_HEADING: t"Press {key(Action.NEW_QUESTION)} to write your own"}


@dataclass(frozen=True, slots=True)
class Recording:
    """What was said for a task, kept until the model can answer."""

    task: str
    pcm: bytes


@dataclass(frozen=True, slots=True, kw_only=True)
class Situation:
    """What is going on now, which decides the actions that are allowed."""

    phase: Phase
    own: bool
    loaded: bool
    hearing: bool
    pending: bool
    example: int | None
    answered: bool


def allowed(action: Action, now: Situation) -> bool:
    """Whether `action` can run `now`."""
    idle = now.phase is Phase.IDLE
    recording = now.phase is Phase.RECORDING
    talk = recording or (idle and now.hearing)
    match action:
        case Action.TALK:
            return talk
        case Action.RUN:
            return talk if now.example is None else idle and now.loaded
        case Action.LISTEN:
            return now.example is not None and not recording
        case Action.CANCEL:
            return recording or now.pending
        case Action.HOME:
            return idle and not now.pending
        case Action.HISTORY:
            return now.answered and not recording
        case Action.PICK_MICROPHONE | Action.SEARCH | Action.NEW_QUESTION:
            return idle
        case Action.EDIT_QUESTION:
            return idle and now.own
        case Action.HELP:
            return True


def shown(action: Action, now: Situation) -> bool | None:
    """Whether the footer offers `action` `now`, or greys it out as `None` rather than hide it."""
    if allowed(action, now):
        return True
    return False if action in HIDDEN_ACTIONS else None


def hint(now: Situation, talk_state: TalkState) -> Hint:
    """What to do with your voice `now`, given how the talk key is held."""
    match now.phase, talk_state:
        case Phase.RECORDING, TalkState.HOLDING:
            return Hint.HOLDING
        case Phase.RECORDING, TalkState.LOCKED:
            return Hint.LOCKED
        case Phase.RECORDING, _:
            return Hint.DECIDING
        case Phase.ANSWERING, _:
            return Hint.ANSWERING
    if not now.hearing:
        return Hint.DEAF
    return Hint.KEPT if now.pending else Hint.START


def progress(now: Situation) -> str | None:
    """What the model is doing about the answer awaited `now`, if one is."""
    return "Thinking" if now.phase is Phase.ANSWERING else None


def groups(offered: Mapping[str, Summary]) -> dict[str, dict[str, str]]:
    """The title of each task by name, under your questions or how it is answered."""
    grouped: dict[str, dict[str, str]] = {OWN_HEADING: {}} | {
        KIND_LABELS[kind]: {} for kind in Kind
    }
    for name, task in offered.items():
        grouped[OWN_HEADING if task.own else KIND_LABELS[task.kind]][name] = task.title
    return grouped
