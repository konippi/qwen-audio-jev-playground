"""The model's latest answer."""

from dataclasses import dataclass
from typing import ClassVar

from rich.bar import Bar
from rich.color import Color
from rich.console import Console, ConsoleOptions, Group, RenderableType, RenderResult
from rich.spinner import Spinner
from rich.style import Style
from rich.table import Table
from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget

from qwen_audio_jev_playground.answers import (
    ChoiceResult,
    Judgement,
    Probabilities,
    ScoreResult,
    Verdict,
    YesOrNoResult,
    numeral,
)
from qwen_audio_jev_playground.tasks import Score, Summary
from qwen_audio_jev_playground.tui.text import CONCLUSION_STYLE, MUTED_STYLE, mark_of
from qwen_audio_jev_playground.tui.turns import Answer, Failure, Turn

SPINNER = Spinner("dots")  # The frames and pace of whatever spins here
SPIN_S = SPINNER.interval / 1000


class AnswerPanel(Widget):
    """The answer as a choice, yes or score with the label of an example, or what is awaited."""

    COMPONENT_CLASSES: ClassVar[set[str]] = {"answer-panel--bar"}
    DEFAULT_CSS = """
    AnswerPanel {
        height: auto;
        min-height: 5;
        padding: 0 1;
        &.-error {
            color: $error;
            text-style: bold;
        }
        & > .answer-panel--bar {
            color: $secondary;
        }
    }
    """
    DEFAULT_CLASSES = "section"
    BORDER_TITLE = " Answer "

    turn: reactive[Turn | None] = reactive(None, layout=True)
    progress: reactive[str | None] = reactive(None, layout=True, init=False)
    loaded: reactive[bool] = reactive(True, init=False)

    def __init__(self) -> None:
        super().__init__()
        self._spinner = Spinner(SPINNER.name)

    def watch_turn(self, turn: Turn | None) -> None:
        """Show an error in its own style."""
        self.set_class(turn is not None and isinstance(turn.outcome, Failure), "-error")
        self._spin()

    def watch_progress(self, progress: str | None) -> None:
        """Rewind the spinner once the model is done."""
        if progress is None:
            self._spinner = Spinner(SPINNER.name)
        self._spin()

    def render(self) -> RenderableType:
        """The answer, drawn at render time so it follows the theme."""
        color = self.get_component_rich_style("answer-panel--bar").color or Color.default()
        if self.turn is None:
            if self.progress is None:
                empty = "No answer yet" if self.loaded else "Answers once the model has started"
                return Text(empty, style=MUTED_STYLE)
            return self._waiting(self.progress, color)
        match self.turn.outcome:
            case Failure(error):
                return Text(error)
            case Answer(verdict, judgement):
                shape = _shape(self.turn.question, verdict, color)
                label = () if judgement is None else (_expected(judgement),)
                return Group(shape.headline, *label, *shape.detail)

    def _spin(self) -> None:
        """Redraw for the spinner only while it is what shows."""
        spinning = self.turn is None and self.progress is not None
        if spinning != (self.auto_refresh is not None):
            self.auto_refresh = SPIN_S if spinning else None

    def _waiting(self, progress: str, color: Color) -> Spinner:
        """The spinner beside what the model is busy with."""
        style = Style(color=color)
        self._spinner.update(text=Text(progress, style=style), style=style)
        return self._spinner


@dataclass(frozen=True, slots=True)
class Shape:
    """An answer's headline and what is drawn under it."""

    headline: Text
    detail: tuple[RenderableType, ...]


def _shape(task: Summary, verdict: Verdict, color: Color) -> Shape:
    """How `verdict` on `task` is drawn."""
    match verdict, task.answers:
        case YesOrNoResult() as leaning, _:
            return _yes_or_no(leaning, color)
        case ChoiceResult() as choice, _:
            return _choice(choice, color)
        case ScoreResult() as score, Score() as scale:
            return _score(scale, score, color)
        case _:
            raise ValueError(f"{task.title} is not rated on a scale, yet the answer is a score")


def _expected(judgement: Judgement) -> Text:
    """The label, marked right or wrong when that is clear-cut."""
    label = Text.assemble(("Expected ", MUTED_STYLE), judgement.expected, "  ")
    if judgement.correct is not None:
        mark = mark_of(judgement.correct)
        label.append(mark.symbol, mark.style)
    return label


def _choice(verdict: ChoiceResult, color: Color) -> Shape:
    """The picked option, then every option from the likeliest."""
    label, probability = verdict.probabilities[0]
    headline = _headline(label, f"{probability:.3f}")
    return Shape(headline, (Text(), _bars(verdict.probabilities, color)))


def _yes_or_no(verdict: YesOrNoResult, color: Color) -> Shape:
    """How likely yes is in words and on a line from no to yes."""
    headline = _headline(verdict.leaning, f"{verdict.yes:.3f}")
    return Shape(headline, (Track(verdict.yes, "No", "Yes", color),))


def _score(scale: Score, verdict: ScoreResult, color: Color) -> Shape:
    """The expected score on `scale`, then each level in scale order."""
    low, high = numeral(scale.low), numeral(scale.high)
    headline = _headline(f"{verdict.value:.1f} / {high}", f"most likely {verdict.likeliest}")
    span = scale.high - scale.low
    track = Track((verdict.value - scale.low) / span, low, high, color)
    return Shape(headline, (track, Text(), _bars(verdict.probabilities, color)))


def _headline(conclusion: str, detail: str) -> Text:
    return Text.assemble((conclusion, CONCLUSION_STYLE), f"  {detail}")


def _bars(options: Probabilities, color: Color) -> Table:
    """A bar and the probability for each option, in the given order."""
    table = Table.grid(padding=(0, 1), expand=True)
    table.add_column(no_wrap=True)
    table.add_column(ratio=1)
    table.add_column(justify="right")
    for label, probability in options:
        table.add_row(Text(label), Bar(1.0, 0.0, probability, color=color), f"{probability:.3f}")
    return table


@dataclass(frozen=True, slots=True)
class Track:
    """A line between two labelled ends with a mark at a fraction of the way, or at an end."""

    fraction: float
    low: str
    high: str
    color: Color

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        """The line as wide as the panel allows."""
        span = max(options.max_width - len(self.low) - len(self.high) - 2, 1)
        at = round(min(max(self.fraction, 0), 1) * (span - 1))
        yield Text.assemble(
            f"{self.low} ",
            ("─" * at, MUTED_STYLE),
            ("●", Style(color=self.color, bold=True)),
            ("─" * (span - 1 - at), MUTED_STYLE),
            f" {self.high}",
        )
