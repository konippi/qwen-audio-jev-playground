import copy
import math

import pytest

from qwen_audio_jev_playground import answers
from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.exceptions import PlaygroundError

ANSWERS = {
    "emotion": {
        "type": "choice",
        "choice": "neutral",
        "probabilities": {
            "anger": 0.1,
            "disgust": 0.0,
            "fear": 0.0,
            "joy": 0.0,
            "neutral": 0.9,
            "sadness": 0.0,
        },
    },
    "sarcasm": {"type": "noul", "noul": 0.25},
    "quality": {
        "type": "score",
        "score": 1.5,
        "legend": {
            "0": "Very poor (1)",
            "1": "Poor (2)",
            "2": "Fair (3)",
            "3": "Good (4)",
            "4": "Excellent (5)",
        },
        "probabilities": {"0": 0.0, "1": 0.5, "2": 0.5, "3": 0.0, "4": 0.0},
        "mapped_score": 2.5,
    },
}


def _answer(task, noul=None):
    """The SDK's answer for `task`, with yes as likely as `noul` when given."""
    answer = copy.deepcopy(ANSWERS[task])
    return answer if noul is None else answer | {"noul": noul}


def _verdict(task, noul=None):
    """The verdict in the SDK's answer for `task`."""
    return answers.verdict(Kind(ANSWERS[task]["type"]), _answer(task, noul))


@pytest.mark.parametrize(
    ("task", "shape", "summary"),
    [
        ("emotion", answers.ChoiceResult, "neutral"),
        ("sarcasm", answers.YesOrNoResult, "yes 0.250"),
        ("quality", answers.ScoreResult, "score 2.50"),
    ],
    ids=list(Kind),
)
def test_verdict_summarizes_on_the_task_scale(task, shape, summary):
    verdict = _verdict(task)
    assert (type(verdict), verdict.summary) == (shape, summary)
    assert sum(p for _, p in verdict.probabilities) == pytest.approx(1)


@pytest.mark.parametrize(
    ("yes", "leaning"),
    [(0.7, "Likely yes"), (0.69, "Uncertain"), (0.31, "Uncertain"), (0.3, "Likely no")],
)
def test_a_yes_or_no_leans_only_when_it_is_likely(yes, leaning):
    assert answers.YesOrNoResult(yes).leaning == leaning


def test_a_score_names_its_likeliest_level():
    assert (
        answers.ScoreResult(2.4, (("Poor", 0.1), ("Good", 0.5), ("Fair", 0.4))).likeliest == "Good"
    )


@pytest.mark.parametrize(
    ("task", "first"),
    [("emotion", ("neutral", 0.9)), ("sarcasm", ("yes", 0.25))],
    ids=[Kind.CHOICE, Kind.NOUL],
)
def test_the_likeliest_option_or_yes_comes_first(task, first):
    assert _verdict(task).probabilities[0] == pytest.approx(first)


def test_verdict_keeps_score_levels_in_scale_order():
    answer = _answer("quality")
    verdict = answers.verdict(Kind.SCORE, answer)
    labels = [label for label, _ in verdict.probabilities]
    assert labels == [answers.level(label) for label in answer["legend"].values()]


def test_verdict_falls_back_to_the_level_index_without_values():
    answer = _answer("quality")
    del answer["mapped_score"]
    verdict = answers.verdict(Kind.SCORE, answer)
    assert verdict == answers.ScoreResult(answer["score"], verdict.probabilities)


@pytest.mark.parametrize(
    ("kind", "answer"),
    [
        (Kind.NOUL, None),
        (Kind.NOUL, ANSWERS["emotion"]),
        (Kind.NOUL, {"noul": "yes"}),
        (Kind.NOUL, {"noul": math.nan}),
        (Kind.NOUL, {"noul": 1.5}),
        (Kind.CHOICE, ANSWERS["emotion"] | {"probabilities": {}}),
        (Kind.CHOICE, ANSWERS["emotion"] | {"probabilities": {"neutral": math.nan}}),
        (Kind.CHOICE, ANSWERS["emotion"] | {"choice": "boredom"}),
        (Kind.SCORE, ANSWERS["quality"] | {"mapped_score": math.inf}),
        (Kind.SCORE, ANSWERS["quality"] | {"legend": {"0": "Very poor (1)"}}),
        (Kind.SCORE, ANSWERS["quality"] | {"probabilities": []}),
    ],
    ids=[
        "not-an-answer",
        "another-kind",
        "yes-in-words",
        "yes-not-a-number",
        "yes-above-one",
        "no-options",
        "option-not-a-number",
        "choice-not-offered",
        "score-not-finite",
        "level-without-a-name",
        "levels-not-named",
    ],
)
def test_an_answer_that_cannot_be_drawn_is_refused(kind, answer):
    with pytest.raises(PlaygroundError, match="cannot be read"):
        answers.verdict(kind, answer)


@pytest.mark.parametrize(
    ("task", "target", "noul", "expected", "correct"),
    [
        ("sarcasm", 1.0, 1.0, "yes", True),
        ("sarcasm", 0.0, 0.9, "no", False),
        ("sarcasm", 1, answers.YES_THRESHOLD, "yes", True),
        ("sarcasm", 0.3, 0.9, "0.3", None),
        ("emotion", "neutral", None, "neutral", True),
        ("emotion", "joy", None, "joy", False),
        ("quality", 3.41666, None, "3.42", None),
    ],
    ids=[
        "sarcasm-right",
        "sarcasm-wrong",
        "sarcasm-at-threshold",
        "sarcasm-soft-label",
        "emotion-right",
        "emotion-wrong",
        "quality-unjudged",
    ],
)
def test_judge_compares_the_answer_with_the_label(task, target, noul, expected, correct):
    verdict = _verdict(task, noul)
    assert answers.judge(target, verdict) == answers.Judgement(expected, correct)


@pytest.mark.parametrize(
    ("label", "name"),
    [
        ("Very poor (1)", "Very poor (1)"),
        ("007", "007"),
        ("10 on the original rating scale", "10"),
        ("3.33333 on the original rating scale", "3.3"),
        ("1234567.89 on the original rating scale", "1234567.9"),
    ],
    ids=["words", "a-number-as-written", "whole", "decimals", "large"],
)
def test_only_a_number_on_the_original_scale_is_named_to_one_decimal_place(label, name):
    assert answers.level(label) == name
