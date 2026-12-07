"""Read a past turn in full."""

from typing import ClassVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Footer

from qwen_audio_jev_playground.tui.turns import Turn
from qwen_audio_jev_playground.tui.widgets import AnswerPanel, QuestionPanel


class TurnDetail(ModalScreen[None]):
    """A turn over the playground, as it was asked and answered."""

    DEFAULT_CSS = """
    TurnDetail > Vertical {
        width: 70;
        padding: 0 1;
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "dismiss", "Close")]

    def __init__(self, turn: Turn) -> None:
        super().__init__()
        self._turn = turn

    def compose(self) -> ComposeResult:
        """The question above the answer, under when and what was asked."""
        with Vertical(classes="dialog") as frame:
            frame.border_title = Text(f" {self._turn.at:%H:%M:%S} · {self._turn.label} ")
            yield QuestionPanel()
            yield AnswerPanel()
        yield Footer()

    def on_mount(self) -> None:
        """Fill in the turn."""
        self.query_one(QuestionPanel).show(self._turn.question)
        self.query_one(AnswerPanel).turn = self._turn
