"""The SDK's example task catalog, read as data without running the SDK."""

import json
import re
import wave
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from qwen_audio_jev_playground import config, fs
from qwen_audio_jev_playground.answers import Kind, level

ATTACHMENT_RE = re.compile(r"\baudio_0\b")  # The SDK's name for the one recording a task asks about


@cache
def catalog() -> Mapping[str, dict[str, Any]]:
    """Every example task by name."""
    return json.loads((config.EXAMPLES_DIR / "tasks" / "catalog.json").read_text())["tasks"]


@dataclass(frozen=True, slots=True, kw_only=True)
class Example:
    """A labelled clip that ships with a task, under the examples folder, with its own request."""

    request: Request
    clip: str
    target: float | str
    source: str
    seconds: float


@dataclass(frozen=True, slots=True)
class Choice:
    """The options one of which is picked."""

    options: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class YesOrNo:
    """A yes or a no."""


@dataclass(frozen=True, slots=True)
class Score:
    """The levels of a score from the lowest, and the values at its two ends."""

    levels: tuple[str, ...]
    low: float
    high: float


type Answers = Choice | YesOrNo | Score
type Request = Mapping[str, Any]  # A question as the SDK takes it, without the audio


@dataclass(frozen=True, slots=True, kw_only=True)
class Summary:
    """A task's title, its question as a reader sees it, how it is answered, and its examples."""

    title: str
    answers: Answers
    question: str = ""
    own: bool = False
    request: Request = field(default_factory=dict)
    examples: tuple[Example, ...] = ()

    @property
    def kind(self) -> Kind:
        """How the task is answered, as the SDK spells it."""
        match self.answers:
            case Choice():
                return Kind.CHOICE
            case YesOrNo():
                return Kind.NOUL
            case Score():
                return Kind.SCORE


def summaries() -> dict[str, Summary]:
    """The summary of every task that a single recording can answer, by name."""
    return {name: describe(name) for name, task in catalog().items() if _takes_one_clip(task)}


def describe(name: str) -> Summary:
    """The summary of `name`, which a single recording must be able to answer."""
    task = _single_recording_entry(name)
    return summarize(_without_audio(task["request"]), task["title"], shipped=examples(name))


def summarize(
    request: Request,
    title: str,
    *,
    own: bool = False,
    shipped: tuple[Example, ...] = (),
) -> Summary:
    """The summary of `request` titled `title`, with the examples `shipped` with it."""
    return Summary(
        title=title,
        answers=_answers(request),
        question=ATTACHMENT_RE.sub("the audio", request["question"]),
        own=own,
        request=request,
        examples=shipped,
    )


def _answers(request: Request) -> Answers:
    """How `request` is answered."""
    criteria = request.get("criteria", ())
    match Kind(request["task"]):
        case Kind.NOUL:
            return YesOrNo()
        case Kind.CHOICE:
            return Choice(tuple(criteria))
        case Kind.SCORE:
            values = request.get("score_values") or range(len(criteria))
            return Score(tuple(level(name) for name in criteria), min(values), max(values))


def examples(name: str) -> tuple[Example, ...]:
    """The labelled clips that ship with `name`, or none when its publisher keeps the audio."""
    task = _entry(name)
    if task["audio_availability"] != "bundled":
        return ()
    samples = config.EXAMPLES_DIR / task["samples"]
    rows = map(json.loads, filter(str.strip, samples.read_text().splitlines()))
    return tuple(_example(row, samples.parent) for row in rows)


def asked(task: Summary, example: int | None) -> Summary:
    """What `task` asks of its `example`, which has its own options, or of a recording."""
    if example is None:
        return task
    return summarize(task.examples[example].request, task.title, shipped=task.examples)


def clip(path: str) -> Path:
    """The file of an example's `path` among the downloaded examples."""
    return fs.inside(config.EXAMPLES_DIR, path)


def template(name: str) -> dict[str, Any]:
    """The task's request without audio."""
    return _without_audio(_single_recording_entry(name)["request"])


def _entry(name: str) -> dict[str, Any]:
    tasks = catalog()
    if name not in tasks:
        raise ValueError(f"unknown task {name!r}")
    return tasks[name]


def _single_recording_entry(name: str) -> dict[str, Any]:
    """The catalog entry for `name`, unless it needs a stream or several recordings."""
    task = _entry(name)
    if not _takes_one_clip(task):
        raise ValueError(f"{name!r} needs a stream or several recordings, not one")
    return task


def _takes_one_clip(task: dict[str, Any]) -> bool:
    """Whether `task` asks about one recording rather than a stream or several."""
    request = task["request"]
    return not request.get("streaming") and len(request["audio"]) == 1


def _example(row: Mapping[str, Any], folder: Path) -> Example:
    """The example in `row`, whose clip is named relative to `folder`."""
    path = (folder / row["request"]["audio"][0]).resolve()
    return Example(
        request=_without_audio(row["request"]),
        clip=path.relative_to(config.EXAMPLES_DIR.resolve()).as_posix(),
        target=row["target"],
        source=row["provenance"]["dataset"],
        seconds=_seconds(path),
    )


def _seconds(path: Path) -> float:
    """How long the WAV at `path` plays."""
    with wave.open(str(path)) as audio:
        return audio.getnframes() / audio.getframerate()


def _without_audio(request: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in request.items() if key != "audio"}
