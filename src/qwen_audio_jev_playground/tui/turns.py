"""What was asked and how it ended, kept as it was then."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from qwen_audio_jev_playground.answers import Judgement, Verdict
from qwen_audio_jev_playground.tasks import Summary


@dataclass(frozen=True, slots=True)
class Ask:
    """A task put to your voice, or to the example clip at an index."""

    task: str
    example: int | None = None


@dataclass(frozen=True, slots=True)
class Answer:
    """The verdict on a turn, judged against the label when it was on an example."""

    verdict: Verdict
    judgement: Judgement | None = None


@dataclass(frozen=True, slots=True)
class Failure:
    """Why a turn has no verdict."""

    error: str


@dataclass(frozen=True, slots=True)
class Turn:
    """One question as it was asked, with the verdict on it or why there is none."""

    ask: Ask
    question: Summary
    outcome: Answer | Failure
    at: datetime = field(default_factory=lambda: datetime.now())

    @property
    def label(self) -> str:
        """What the turn is listed as."""
        title = self.question.title if self.question.own else self.ask.task
        return title if self.ask.example is None else f"{title} · example {self.ask.example + 1}"

    @property
    def conclusion(self) -> str:
        """How it ended in a few words."""
        match self.outcome:
            case Answer(verdict):
                return verdict.summary
            case Failure():
                return "error"


@dataclass(frozen=True, slots=True)
class Judged:
    """What the model said about an example, judged against its label."""

    said: str
    judgement: Judgement


def judged(turns: Iterable[Turn], task: str) -> dict[int, Judged]:
    """How the latest run of each example of `task` went, given `turns` from the newest."""
    latest: dict[int, Judged] = {}
    for turn in turns:
        match turn:
            case Turn(Ask(name, int(example)), outcome=Answer(verdict, Judgement() as judgement)):
                if name == task:
                    latest.setdefault(example, Judged(verdict.summary, judgement))
    return latest
