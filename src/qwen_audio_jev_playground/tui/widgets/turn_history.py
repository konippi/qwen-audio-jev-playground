"""Every turn so far, each of which opens to be read in full."""

from dataclasses import dataclass
from typing import ClassVar

from rich.text import Text
from textual import on
from textual.binding import Binding, BindingType
from textual.message import Message
from textual.reactive import var
from textual.widgets import DataTable

from qwen_audio_jev_playground.tui.actions import Action, key
from qwen_audio_jev_playground.tui.text import drawn
from qwen_audio_jev_playground.tui.turns import Turn

BROWSED_TITLE = t" History · {key(Action.HISTORY)} "  # The title once there is a turn to browse


class TurnHistory(DataTable[Text]):
    """One row per turn, newest first, with a cursor only while it is browsed."""

    BORDER_TITLE = " History "
    DEFAULT_CLASSES = "section"
    BINDINGS: ClassVar[list[BindingType]] = [Binding("enter", "select_cursor", "Details")]
    DEFAULT_CSS = """
    TurnHistory {
        height: 1fr;
    }
    """

    turns: var[tuple[Turn, ...]] = var((), init=False)

    @dataclass
    class Opened(Message):
        """A turn was chosen to be read in full."""

        turn: Turn

    def __init__(self) -> None:
        super().__init__(cursor_type="row", show_cursor=False)

    def on_mount(self) -> None:
        """Add the columns."""
        self.add_columns("Time", "Task", "Answer")

    def watch_has_focus(self, _has_focus: bool) -> None:
        """Show the cursor only while the history is browsed."""
        super().watch_has_focus(_has_focus)
        self.show_cursor = self.has_focus

    def watch_turns(self, was: tuple[Turn, ...], turns: tuple[Turn, ...]) -> None:
        """List `turns` from the newest, leaving the cursor on the turn that is being read."""
        reading = self.cursor_row + len(turns) - len(was) if self.has_focus else 0
        if turns:
            self.border_title = drawn(BROWSED_TITLE)
        self.clear()
        for turn in turns:
            self.add_row(Text(f"{turn.at:%H:%M:%S}"), Text(turn.label), Text(turn.conclusion))
        self.move_cursor(row=reading)

    @on(DataTable.RowSelected)
    def _open(self, event: DataTable.RowSelected) -> None:
        """Report the turn under the cursor."""
        event.stop()
        self.post_message(self.Opened(self.turns[event.cursor_row]))
