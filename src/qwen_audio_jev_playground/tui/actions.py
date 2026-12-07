"""The actions the playground screen offers, and the keys that run them."""

from dataclasses import dataclass
from enum import StrEnum


class Action(StrEnum):
    """An action of the playground screen, run by `action_<value>`."""

    TALK = "talk"
    RUN = "run"
    LISTEN = "listen"
    CANCEL = "cancel"
    HOME = "home"
    HISTORY = "history"
    PICK_MICROPHONE = "pick_microphone"
    SEARCH = "search"
    NEW_QUESTION = "new_question"
    EDIT_QUESTION = "edit_question"
    HELP = "help"


KEYS = {
    Action.TALK: "space",
    Action.RUN: "enter",
    Action.LISTEN: "p",
    Action.CANCEL: "escape",
    Action.HOME: "escape",
    Action.HISTORY: "h",
    Action.PICK_MICROPHONE: "d",
    Action.SEARCH: "slash",
    Action.NEW_QUESTION: "n",
    Action.EDIT_QUESTION: "e",
    Action.HELP: "question_mark",
}
KEY_ABBREVIATIONS = {"escape": "esc"}  # The keys that the footer abbreviates


@dataclass(frozen=True, slots=True)
class Key:
    """A key as the footer names it, which a sentence draws apart from its words."""

    label: str


def key(action: Action) -> Key:
    """The key that runs `action`."""
    name = KEYS[action]
    return Key(KEY_ABBREVIATIONS.get(name, name))
