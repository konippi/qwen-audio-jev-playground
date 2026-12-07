"""Where a task is tried, with your voice or an example clip."""

import time

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.reactive import var
from textual.timer import Timer

from qwen_audio_jev_playground.tasks import Summary
from qwen_audio_jev_playground.tui.hints import Hint
from qwen_audio_jev_playground.tui.turns import Turn, judged
from qwen_audio_jev_playground.tui.widgets.answer_panel import SPIN_S, SPINNER, AnswerPanel
from qwen_audio_jev_playground.tui.widgets.example_list import ExampleList
from qwen_audio_jev_playground.tui.widgets.input_list import InputList
from qwen_audio_jev_playground.tui.widgets.question_panel import QuestionPanel
from qwen_audio_jev_playground.tui.widgets.turn_history import TurnHistory


class TryPane(Vertical):
    """The question, the inputs, the latest answer and all so far, framed with the model's state."""

    DEFAULT_CLASSES = "frame"
    DEFAULT_CSS = """
    TryPane {
        padding: 0 1;
        border-subtitle-style: dim;
        & > InputList {
            margin-bottom: 1;
        }
        & > TurnHistory {
            margin-top: 1;
        }
    }
    """

    device: var[str | None] = var(None, init=False)
    turns: var[tuple[Turn, ...]] = var((), init=False)
    hint: var[Hint] = var(Hint.START, init=False)
    progress: var[str | None] = var(None, init=False)
    recording: var[bool] = var(False, init=False)
    answer: var[Turn | None] = var(None, init=False)
    loaded: var[bool] = var(True)

    def __init__(self) -> None:
        super().__init__()
        self._offered = ""
        self._created = time.monotonic()
        self._spinning: Timer | None = None

    def compose(self) -> ComposeResult:
        """The question above the inputs above the answer above the history."""
        yield QuestionPanel()
        yield InputList().data_bind(TryPane.device, TryPane.hint, TryPane.recording)
        yield AnswerPanel().data_bind(
            TryPane.loaded, turn=TryPane.answer, progress=TryPane.progress
        )
        yield TurnHistory().data_bind(TryPane.turns)

    def watch_loaded(self, loaded: bool) -> None:
        """Spin on the frame while the model starts, and clear it once it has."""
        if self._spinning is not None:
            self._spinning.stop()
        if loaded:
            self.border_subtitle = ""
        else:
            self._spinning = self.set_interval(SPIN_S, self._show_starting)
            self._show_starting()

    def watch_turns(self, turns: tuple[Turn, ...]) -> None:
        """Show on each example of the task how its latest run went."""
        self.query_one(ExampleList).show_outcomes(judged(turns, self._offered))

    def show_task(self, name: str, task: Summary) -> None:
        """Offer `task`, known as `name`, with your voice in use."""
        self._offered = name
        self.query_one(QuestionPanel).show(task)
        self.query_one(InputList).show(task.examples, judged(self.turns, name))

    def _show_starting(self) -> None:
        """Say on the frame that the model is starting, and for how long it has been."""
        elapsed = time.monotonic() - self._created
        frame = SPINNER.frames[int(elapsed / SPIN_S) % len(SPINNER.frames)]
        self.border_subtitle = f" {frame} Starting the model {int(elapsed)}s "
