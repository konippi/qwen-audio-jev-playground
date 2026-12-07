import re

import pytest

from qwen_audio_jev_playground import questions, tasks
from qwen_audio_jev_playground.answers import Kind


def labels(verdict):
    """The options `verdict` gave a probability to."""
    return {label for label, _ in verdict.probabilities}


@pytest.mark.parametrize(
    ("task", "summary"),
    [("emotion", r"[a-z]+"), ("sarcasm", r"yes \d\.\d{3}"), ("quality", r"score \d\.\d{2}")],
    ids=["choice", "noul", "score"],
)
def test_each_kind_of_answer_reads_as_a_verdict(session, pcm, clip, task, summary):
    request = tasks.template(task)
    verdict = session.answer(request, pcm(clip(task)))
    assert re.fullmatch(summary, verdict.summary)
    assert sum(p for _, p in verdict.probabilities) == pytest.approx(1, abs=1e-3)
    criteria = request.get("criteria")
    if isinstance(criteria, list):
        assert labels(verdict) == set(criteria)


def test_a_question_of_your_own_is_answered(session, pcm, clip):
    request = questions.build(
        questions.Draft(Kind.CHOICE, "How does the speaker sound?", ("calm", "excited"))
    )
    verdict = session.answer(request, pcm(clip("emotion")))
    assert labels(verdict) == {"calm", "excited"}


def test_an_example_clip_is_answered_with_its_own_question(session):
    example = tasks.describe("speech_understanding").examples[0]
    verdict = session.answer_clip(example.request, example.clip)
    assert labels(verdict) == set(example.request["criteria"])
