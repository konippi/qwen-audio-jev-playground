"""Choose the microphone."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.screen import ModalScreen
from textual.widgets import Footer, OptionList

from qwen_audio_jev_playground import microphone


@dataclass(frozen=True, slots=True)
class Chosen:
    """The microphone that was chosen, or none for the system's choice."""

    device: str | None


class MicrophonePicker(ModalScreen[Chosen | None]):
    """The microphones over the playground, returning the chosen one or nothing if dismissed."""

    DEFAULT_CSS = """
    MicrophonePicker > OptionList {
        width: 60;
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "choose", "Choose", priority=True),
        Binding("escape", "dismiss", "Cancel"),
    ]

    def __init__(self, devices: Sequence[str], device: str | None) -> None:
        """Offer the system's choice and `devices`, with `device` highlighted."""
        super().__init__()
        self._choices: list[str | None] = [None, *devices]
        self._device = device

    def compose(self) -> ComposeResult:
        """The microphones above the keys."""
        names = (Text(microphone.label(choice)) for choice in self._choices)
        listed = OptionList(*names, classes="dialog")
        listed.border_title = " Microphone "
        yield listed
        yield Footer()

    def on_mount(self) -> None:
        """Highlight the microphone in use."""
        self.query_one(OptionList).highlighted = self._choices.index(self._device)

    def action_choose(self) -> None:
        """Close with the highlighted microphone."""
        self.query_one(OptionList).action_select()

    @on(OptionList.OptionSelected)
    def _chosen(self, event: OptionList.OptionSelected) -> None:
        """Close with the chosen microphone."""
        self.dismiss(Chosen(self._choices[event.option_index]))
