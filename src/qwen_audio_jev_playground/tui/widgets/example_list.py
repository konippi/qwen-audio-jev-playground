"""The example clips of a task, with how the last run of each went."""

from collections.abc import Mapping, Sequence
from typing import ClassVar

from rich.table import Table
from rich.text import Text
from textual.binding import BindingType
from textual.message import Message
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from qwen_audio_jev_playground.tasks import Example
from qwen_audio_jev_playground.tui.text import MUTED_STYLE, mark_of
from qwen_audio_jev_playground.tui.turns import Judged
from qwen_audio_jev_playground.tui.widgets.bindings import INPUT_BINDINGS

NAME_WIDTH = 10  # Room for "Example 99"
SECONDS_WIDTH = 6  # Room for clips up to 999.9s
GAP = (0, 2)  # The cells between the columns of a row


class ExampleList(OptionList):
    """One row per example clip, with how its last run went."""

    DEFAULT_CSS = """
    ExampleList {
        height: auto;
        max-height: 8;
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [*INPUT_BINDINGS]

    class MovedUp(Message):
        """The cursor moved up off the first row."""

    def __init__(self) -> None:
        super().__init__(compact=True)
        self._examples: Sequence[Example] = ()
        self._outcomes: Mapping[int, Judged] = {}

    def show(self, examples: Sequence[Example], outcomes: Mapping[int, Judged]) -> None:
        """Offer `examples` with the `outcomes` of those that ran, or hide when there are none."""
        self._examples = examples
        self._outcomes = outcomes
        self.set_options(Option(self._prompt(index)) for index in range(len(examples)))
        self.display = bool(examples)

    def show_outcomes(self, outcomes: Mapping[int, Judged]) -> None:
        """Show on each example how its latest run went, as `outcomes` has it by index."""
        changed = [index for index in outcomes if outcomes[index] != self._outcomes.get(index)]
        self._outcomes = outcomes
        for index in changed:
            self.replace_option_prompt_at_index(index, self._prompt(index))

    def action_cursor_up(self) -> None:
        """Move up a row, or off the first one."""
        if self.highlighted in (None, 0):
            self.post_message(self.MovedUp())
        else:
            super().action_cursor_up()

    def on_focus(self) -> None:
        """Start on the first example."""
        if self.highlighted is None and self.option_count:
            self.highlighted = 0

    def _prompt(self, index: int) -> Table:
        """The row of the example at `index`."""
        seconds = Text(f"{self._examples[index].seconds:.1f}s", style=MUTED_STYLE)
        outcome = self._outcomes.get(index)
        return _example_row(
            f"Example {index + 1}", seconds, "" if outcome is None else _outcome(outcome)
        )


def _outcome(outcome: Judged) -> Text:
    """What the model said, beside the label when unjudged or marked right or wrong."""
    said, judgement = outcome.said, outcome.judgement
    if judgement.correct is None:
        return Text(f"said {said}, label {judgement.expected}", style=MUTED_STYLE)
    mark = mark_of(judgement.correct)
    if judgement.correct:
        return Text(f"{mark.symbol} {said}", style=mark.style)
    return Text(f"{mark.symbol} said {said}", style=mark.style)


def _example_row(name: str, seconds: Text, outcome: Text | str) -> Table:
    """`name`, `seconds` and `outcome` in columns that line up from row to row."""
    row = Table.grid(padding=GAP, expand=True)
    row.add_column(width=NAME_WIDTH, no_wrap=True)
    row.add_column(width=SECONDS_WIDTH, justify="right", no_wrap=True)
    row.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
    row.add_row(name, seconds, outcome)
    return row
