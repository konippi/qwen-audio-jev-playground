"""The row that records your voice."""

from typing import ClassVar

from rich.table import Table
from textual.binding import Binding, BindingType
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget

from qwen_audio_jev_playground import microphone
from qwen_audio_jev_playground.tui.actions import Action, key
from qwen_audio_jev_playground.tui.text import KEY_ON_COLOUR_STYLE, KEY_STYLE, MUTED_STYLE, drawn
from qwen_audio_jev_playground.tui.widgets.bindings import INPUT_BINDINGS

RECORD = "⏺"  # U+23FA, the record symbol
GAP = (0, 2)  # The cells between what the row does and its microphone


class VoiceRow(Widget, can_focus=True):
    """The row that records your voice through a microphone, saying so while it does."""

    DEFAULT_CSS = """
    VoiceRow {
        height: 1;
        &.-current {
            background: $block-cursor-blurred-background;
        }
        &:focus {
            background: $block-cursor-background;
            color: $block-cursor-foreground;
            text-style: $block-cursor-text-style;
        }
        &.-recording {
            color: $error;
            text-style: bold;
        }
        &.-recording:focus {
            background: $error;
            color: $text;
        }
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        *INPUT_BINDINGS,
        Binding("down", "leave", show=False),
    ]

    recording: reactive[bool] = reactive(False, init=False)
    device: reactive[str | None] = reactive(None, init=False)

    class MovedDown(Message):
        """The cursor moved down off the row."""

    class Clicked(Message):
        """The row was clicked to record."""

    def watch_recording(self, recording: bool) -> None:
        """Colour the row while it records."""
        self.set_class(recording, "-recording")

    def render(self) -> Table:
        """What it does, and the microphone at the right edge with the key that changes it."""
        label = f"{RECORD} Recording" if self.recording else f"{RECORD} Record your voice"
        key_style = KEY_ON_COLOUR_STYLE if self.recording or self.has_focus else KEY_STYLE
        change = key(Action.PICK_MICROPHONE)
        device = drawn(t"{microphone.label(self.device)} · {change}", key_style, MUTED_STYLE)
        line = Table.grid(padding=GAP, expand=True)
        line.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
        line.add_column(justify="right", no_wrap=True)
        line.add_row(label, device)
        return line

    def action_leave(self) -> None:
        """Move down to the examples."""
        self.post_message(self.MovedDown())

    def on_click(self) -> None:
        """Report the click."""
        self.post_message(self.Clicked())
