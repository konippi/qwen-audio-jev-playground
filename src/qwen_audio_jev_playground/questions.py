"""Questions you write yourself, kept in a file so they stay on this machine."""

import itertools
import json
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qwen_audio_jev_playground.answers import Kind, numeral
from qwen_audio_jev_playground.config import DATA_DIR
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.fs import write_json
from qwen_audio_jev_playground.tasks import Request, Summary, summarize

STORE_PATH = DATA_DIR / "questions.json"
NAME_PREFIX = "mine-"  # Names your questions apart from the catalog's tasks
OPTION_COUNTS = range(2, 65)  # How many options the SDK accepts for a choice
LEVEL_COUNTS = range(2, 11)  # How many levels the SDK accepts for a score
NOT_NUMBERS_MESSAGE = "Values must be numbers, such as 1 2 3 4 5."


@dataclass(frozen=True, slots=True)
class Lines:
    """How many lines a kind of question takes, and what they are called."""

    allowed: range
    noun: str


LINES = {Kind.CHOICE: Lines(OPTION_COUNTS, "options"), Kind.SCORE: Lines(LEVEL_COUNTS, "levels")}


@dataclass(frozen=True, slots=True)
class Draft:
    """A question as the form holds it, before the SDK's rules are applied."""

    kind: Kind = Kind.CHOICE
    question: str = ""
    lines: tuple[str, ...] = ()
    values: str = ""


def build(draft: Draft) -> dict[str, Any]:
    """The request for `draft`, or the reason the SDK would refuse it."""
    question = draft.question.strip()
    if not question:
        raise ValueError("Write the question first.")
    if draft.kind is Kind.NOUL:
        return {"task": draft.kind, "question": question, "criteria": [0, 1]}
    criteria = _criteria(draft.lines, LINES[draft.kind])
    request: dict[str, Any] = {"task": draft.kind, "question": question, "criteria": criteria}
    if draft.kind is Kind.SCORE:
        request["score_values"] = _score_values(draft.values, len(criteria))
    return request


def draft(request: Request) -> Draft:
    """The draft that `build` makes `request` from."""
    kind = Kind(request["task"])
    lines = () if kind is Kind.NOUL else tuple(request["criteria"])
    values = " ".join(map(numeral, request.get("score_values", [])))
    return Draft(kind, request["question"], lines, values)


def summaries(saved: Mapping[str, Request]) -> dict[str, Summary]:
    """The summary of each saved question by name, titled with the question itself."""
    return {
        name: summarize(request, request["question"], own=True) for name, request in saved.items()
    }


def offered(saved: Mapping[str, Request], catalog: Mapping[str, Summary]) -> dict[str, Summary]:
    """Your `saved` questions ahead of the tasks of `catalog` that are not yours."""
    shipped = {name: task for name, task in catalog.items() if not task.own}
    return summaries(saved) | shipped


def requests(tasks: Mapping[str, Summary]) -> dict[str, dict[str, Any]]:
    """The request of each of your questions among `tasks`, by name."""
    return {name: dict(task.request) for name, task in tasks.items() if task.own}


def kept(tasks: Mapping[str, Summary], name: str, request: Request) -> dict[str, Summary]:
    """`tasks` with your question `name` asking `request`."""
    return offered(requests(tasks) | {name: dict(request)}, tasks)


def dropped(tasks: Mapping[str, Summary], name: str) -> dict[str, Summary]:
    """`tasks` without your question `name`."""
    return {other: task for other, task in tasks.items() if other != name}


def next_name(names: Iterable[str]) -> str:
    """A name for a new question that none of `names` has."""
    taken = set(names)
    candidates = (f"{NAME_PREFIX}{number}" for number in itertools.count(1))
    return next(name for name in candidates if name not in taken)


class Store:
    """Your questions by name in a JSON file."""

    def __init__(self, path: Path = STORE_PATH) -> None:
        self.path = path

    def load(self) -> dict[str, dict[str, Any]]:
        """Every saved question as the form would build it, or none before the first is saved."""
        if not self.path.is_file():
            return {}
        try:
            saved = json.loads(self.path.read_text())["questions"]
            return {name: build(draft(request)) for name, request in saved.items()}
        except (OSError, ValueError, LookupError, TypeError, AttributeError) as exc:
            raise PlaygroundError(f"{self.path} is not a questions file.") from exc

    def save(self, questions: Mapping[str, Request]) -> None:
        """Replace the saved questions with `questions`."""
        write_json(self.path, {"questions": questions})


def _criteria(lines: Iterable[str], rule: Lines) -> list[str]:
    """The lines that are not blank, as many and as distinct as `rule` asks."""
    criteria = [line.strip() for line in lines if line.strip()]
    if len(criteria) not in rule.allowed:
        raise ValueError(f"Give {rule.allowed.start} to {rule.allowed[-1]} {rule.noun}.")
    if len(set(criteria)) != len(criteria):
        raise ValueError(f"The {rule.noun} must be distinct.")
    return criteria


def _score_values(values: str, levels: int) -> list[float]:
    """The rising value of each of `levels`, counted from one when `values` is blank."""
    numbers: Sequence[float] = _numbers(values) or range(1, levels + 1)
    if len(numbers) != levels:
        raise ValueError("Give one value per level.")
    if any(low >= high for low, high in itertools.pairwise(numbers)):
        raise ValueError("Values must rise from the lowest level to the highest.")
    return list(numbers)


def _numbers(values: str) -> list[float]:
    """The numbers in `values`, separated by spaces or commas."""
    try:
        numbers = [float(value) for value in values.replace(",", " ").split()]
    except ValueError:
        raise ValueError(NOT_NUMBERS_MESSAGE) from None
    if not all(map(math.isfinite, numbers)):
        raise ValueError(NOT_NUMBERS_MESSAGE)
    return numbers
