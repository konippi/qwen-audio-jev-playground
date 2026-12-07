"""What the task asks of the input in use and what may be answered."""

from rich.console import Group
from rich.text import Text
from textual.widgets import Static

from qwen_audio_jev_playground.tasks import Choice, Score, Summary, YesOrNo
from qwen_audio_jev_playground.tui.text import HEADING_STYLE, MUTED_STYLE, QUESTION_STYLE


class QuestionPanel(Static):
    """The task's title, its question, and its options or scale."""

    DEFAULT_CSS = """
    QuestionPanel {
        height: auto;
        margin-bottom: 1;
    }
    """

    def show(self, task: Summary) -> None:
        """Show what `task` asks."""
        self.update(
            Group(
                Text(task.title, style=HEADING_STYLE),
                Text(task.question, style=QUESTION_STYLE),
                Text(_options(task), style=MUTED_STYLE),
            )
        )


def _options(task: Summary) -> str:
    """What the model may answer."""
    match task.answers:
        case YesOrNo():
            return "Answers yes or no"
        case Score(levels):
            return f"Rates from {levels[0]} to {levels[-1]}"
        case Choice(options):
            return "Picks one of " + " · ".join(options)
