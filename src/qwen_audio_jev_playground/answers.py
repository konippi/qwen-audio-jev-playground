"""What an SDK answer concludes."""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, TypeIs

from qwen_audio_jev_playground.exceptions import PlaygroundError

ORIGINAL_SCALE_SUFFIX = " on the original rating scale"  # What the SDK appends to numeric levels
YES_THRESHOLD = 0.5  # The probability of yes at or above which an answer counts as yes
LIKELY_THRESHOLD = 0.7  # The probability at or above which a yes, or a no, reads as likely

type Probabilities = tuple[tuple[str, float], ...]


class Kind(StrEnum):
    """How a task is answered, spelled as the SDK spells it."""

    CHOICE = "choice"
    NOUL = "noul"
    SCORE = "score"


@dataclass(frozen=True, slots=True)
class ChoiceResult:
    """The option the model picked, and every option's probability from the likeliest."""

    summary: str
    probabilities: Probabilities


@dataclass(frozen=True, slots=True)
class YesOrNoResult:
    """How likely the model finds a yes."""

    yes: float

    @property
    def summary(self) -> str:
        """The probability of yes in a few words."""
        return f"yes {self.yes:.3f}"

    @property
    def leaning(self) -> str:
        """Which way the answer leans, in words."""
        if self.yes >= LIKELY_THRESHOLD:
            return "Likely yes"
        if self.yes <= 1 - LIKELY_THRESHOLD:
            return "Likely no"
        return "Uncertain"

    @property
    def probabilities(self) -> Probabilities:
        """The probability of yes, then of no."""
        return (("yes", self.yes), ("no", 1 - self.yes))


@dataclass(frozen=True, slots=True)
class ScoreResult:
    """The score the model expects, and every level's probability in scale order."""

    value: float
    probabilities: Probabilities

    @property
    def summary(self) -> str:
        """The score in a few words."""
        return f"score {self.value:.2f}"

    @property
    def likeliest(self) -> str:
        """The level the model finds likeliest."""
        return max(self.probabilities, key=lambda level: level[1])[0]


type Verdict = ChoiceResult | YesOrNoResult | ScoreResult


@dataclass(frozen=True, slots=True)
class Judgement:
    """A label as a reader compares it with the answer, and if the answer was clearly right."""

    expected: str
    correct: bool | None


def judge(target: float | str, verdict: Verdict) -> Judgement:
    """How `verdict` compares with the label `target`, leaving a score or a soft label unjudged."""
    match verdict:
        case YesOrNoResult(yes):
            if target not in (0, 1):
                return Judgement(str(target), None)
            expected = bool(target)
            return Judgement("yes" if expected else "no", (yes >= YES_THRESHOLD) is expected)
        case ScoreResult():
            return Judgement(f"{float(target):.2f}", None)
        case ChoiceResult(summary):
            return Judgement(str(target), summary == str(target))


def verdict(kind: Kind, answer: Any) -> Verdict:
    """The verdict in the `answer` to a `kind` of question, with options in reading order."""
    match kind, answer:
        case Kind.NOUL, {"noul": yes} if _is_probability(yes):
            return YesOrNoResult(yes)
        case Kind.CHOICE, {"choice": str(choice), "probabilities": {**options}} if (
            _is_distribution(options) and choice in options
        ):
            ranked = sorted(options.items(), key=lambda option: option[1], reverse=True)
            return ChoiceResult(choice, tuple(ranked))
        case Kind.SCORE, {"score": score, "legend": {**legend}, "probabilities": {**levels}}:
            value = answer.get("mapped_score", score)
            named = all(isinstance(legend.get(index), str) for index in levels)
            if _is_distribution(levels) and _is_finite(value) and named:
                return ScoreResult(value, tuple((level(legend[i]), p) for i, p in levels.items()))
    raise PlaygroundError(f"The inference container sent an answer that cannot be read: {answer!r}")


def _is_finite(value: object) -> TypeIs[float]:
    return isinstance(value, int | float) and math.isfinite(value)


def _is_probability(value: object) -> TypeIs[float]:
    return _is_finite(value) and 0 <= value <= 1


def _is_distribution(options: Mapping[Any, object]) -> TypeIs[Mapping[str, float]]:
    """Whether `options` gives at least one of them a probability."""
    return bool(options) and all(map(_is_probability, options.values()))


def level(label: str) -> str:
    """A score level's name, or the number it is on the original scale to one decimal place."""
    name = label.removesuffix(ORIGINAL_SCALE_SUFFIX)
    if name == label:
        return label
    try:
        return numeral(round(float(name), 1))
    except ValueError:
        return name


def numeral(number: float) -> str:
    """`number` in the fewest digits that read back as it."""
    return repr(number).removesuffix(".0")
