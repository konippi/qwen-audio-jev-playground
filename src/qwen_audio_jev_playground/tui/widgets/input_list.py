"""Recording your voice, with its gauges, above the task's example clips, to run one."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from rich.text import Text
from textual import events, on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.reactive import var
from textual.widgets import OptionList, Static

from qwen_audio_jev_playground.tasks import Example
from qwen_audio_jev_playground.tui.hints import Hint, Tone
from qwen_audio_jev_playground.tui.text import KEY_ON_COLOUR_STYLE, KEY_STYLE, drawn
from qwen_audio_jev_playground.tui.turns import Judged
from qwen_audio_jev_playground.tui.widgets.example_list import ExampleList
from qwen_audio_jev_playground.tui.widgets.level_meter import LevelMeter
from qwen_audio_jev_playground.tui.widgets.recording_timer import RecordingTimer
from qwen_audio_jev_playground.tui.widgets.voice_row import VoiceRow

COLOURED_TONES = frozenset({Tone.WARNING, Tone.ALERT})  # The tones that already colour the hint


class InputList(Vertical):
    """Your voice with the state of the take, then the examples, with one input in use."""

    DEFAULT_CSS = """
    InputList {
        height: auto;
        & > #voice {
            height: auto;
            margin-bottom: 1;
        }
        & #gauges {
            height: 1;
            padding-left: 2;
        }
        & LevelMeter {
            margin-right: 2;
        }
        & #heading {
            text-style: dim;
        }
        & #hint {
            padding-left: 2;
            &.-muted {
                text-style: dim;
            }
            &.-warning {
                color: $warning;
            }
            &.-alert {
                color: $error;
            }
        }
    }
    """

    device: var[str | None] = var(None, init=False)
    hint: var[Hint] = var(Hint.START)
    recording: var[bool] = var(False, init=False)

    @dataclass
    class Pointed(Message):
        """Another input is in use, an example by index or your voice as `None`."""

        example: int | None

    @dataclass
    class Clicked(Message):
        """An input was clicked to run it, an example by index or your voice as `None`."""

        example: int | None

    def compose(self) -> ComposeResult:
        """The row, gauges and next step for your voice, above the examples."""
        with Vertical(id="voice"):
            yield VoiceRow().data_bind(InputList.device, InputList.recording)
            with Horizontal(id="gauges"):
                yield LevelMeter()
                yield RecordingTimer().data_bind(InputList.recording)
            yield Static(id="hint")
        yield Static(id="heading")
        yield ExampleList()

    def watch_hint(self, hint: Hint) -> None:
        """Show the next step for your voice in its tone."""
        shown = self.query_one("#hint", Static)
        for tone in Tone:
            shown.set_class(tone is hint.tone, f"-{tone}")
        shown.update(
            drawn(hint.text, KEY_ON_COLOUR_STYLE if hint.tone in COLOURED_TONES else KEY_STYLE)
        )

    def watch_recording(self) -> None:
        """Start and end a take with the meter in silence."""
        self.query_one(LevelMeter).reset()

    def show(self, examples: Sequence[Example], outcomes: Mapping[int, Judged]) -> None:
        """Offer `examples` with the `outcomes` of those that ran, and your voice in use."""
        self.query_one(ExampleList).show(examples, outcomes)
        sources = ", ".join(dict.fromkeys(example.source for example in examples))
        heading = self.query_one("#heading", Static)
        heading.update(Text(f"Examples · {sources}"))
        heading.display = bool(examples)
        self._use_voice()

    def _use_voice(self) -> None:
        """Mark your voice as the input in use."""
        self.query_one(ExampleList).highlighted = None
        self.query_one(VoiceRow).add_class("-current")

    @on(VoiceRow.MovedDown)
    def _down(self) -> None:
        """Move from your voice to the first example."""
        examples = self.query_one(ExampleList)
        if examples.option_count:
            examples.focus()

    @on(ExampleList.MovedUp)
    def _up(self) -> None:
        """Move from the first example to your voice."""
        self.query_one(VoiceRow).focus()

    @on(events.DescendantFocus)
    def _focused(self, event: events.DescendantFocus) -> None:
        """Report your voice once its row has the cursor."""
        if isinstance(event.widget, VoiceRow):
            self._use_voice()
            self.post_message(self.Pointed(None))

    @on(OptionList.OptionHighlighted)
    def _point(self, event: OptionList.OptionHighlighted) -> None:
        """Report the highlighted example."""
        event.stop()
        self.query_one(VoiceRow).remove_class("-current")
        self.post_message(self.Pointed(event.option_index))

    @on(OptionList.OptionSelected)
    def _clicked(self, event: OptionList.OptionSelected) -> None:
        """Report the example clicked with the mouse, which may not be highlighted yet."""
        event.stop()
        self.post_message(self.Clicked(event.option_index))

    @on(VoiceRow.Clicked)
    def _voice_clicked(self) -> None:
        """Report a click on your voice."""
        self.post_message(self.Clicked(None))
