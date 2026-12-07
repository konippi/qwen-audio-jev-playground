import contextlib
import json
import tempfile
from pathlib import Path

import pytest
from hypothesis import example, given, reject
from hypothesis import strategies as st

from qwen_audio_jev_playground import questions
from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.questions import Draft
from qwen_audio_jev_playground.tasks import Choice, Score, Summary

numbers = st.lists(st.floats(allow_nan=False, allow_infinity=False), max_size=11)
drafts = st.builds(
    Draft,
    st.sampled_from(Kind),
    st.text(),
    st.lists(st.text(), max_size=12).map(tuple),
    numbers.map(lambda values: " ".join(map(repr, sorted(values)))) | st.text(),
)
json_values = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats() | st.text() | st.sampled_from(Kind),
    lambda inner: st.lists(inner, max_size=4) | st.dictionaries(st.text(), inner, max_size=4),
    max_leaves=8,
)
fields = st.sampled_from(["task", "question", "criteria", "score_values"])


@pytest.mark.parametrize(
    ("kind", "lines", "values", "expected"),
    [
        (Kind.CHOICE, ("calm", " excited ", ""), "", {"criteria": ["calm", "excited"]}),
        (Kind.NOUL, ("ignored",), "", {"criteria": [0, 1]}),
        (
            Kind.SCORE,
            ("low", "mid", "high"),
            "",
            {"criteria": ["low", "mid", "high"], "score_values": [1, 2, 3]},
        ),
        (
            Kind.SCORE,
            ("low", "high"),
            "0, 10",
            {"criteria": ["low", "high"], "score_values": [0.0, 10.0]},
        ),
    ],
    ids=["choice", "yes-or-no", "score-default-values", "score-given-values"],
)
def test_build_makes_a_request(kind, lines, values, expected):
    request = questions.build(Draft(kind, " Is it? ", lines, values))
    assert request == {"task": kind, "question": "Is it?", **expected}


@pytest.mark.parametrize(
    ("kind", "question", "lines", "values", "reason"),
    [
        (Kind.CHOICE, " ", ("a", "b"), "", "Write the question first"),
        (Kind.CHOICE, "Q", ("only",), "", "Give 2 to 64 options"),
        (Kind.CHOICE, "Q", ("a", "a"), "", "The options must be distinct"),
        (Kind.SCORE, "Q", tuple(map(str, range(11))), "", "Give 2 to 10 levels"),
        (Kind.SCORE, "Q", ("a", "a"), "", "The levels must be distinct"),
        (Kind.SCORE, "Q", ("a", "b"), "one two", "Values must be numbers"),
        (Kind.SCORE, "Q", ("a", "b"), "1 inf", "Values must be numbers"),
        (Kind.SCORE, "Q", ("a", "b"), "1 2 3", "Give one value per level"),
        (Kind.SCORE, "Q", ("a", "b"), "2 2", "Values must rise"),
    ],
    ids=[
        "blank-question",
        "one-option",
        "repeated-option",
        "too-many-levels",
        "repeated-level",
        "non-numeric-values",
        "infinite-value",
        "value-count-mismatch",
        "values-not-rising",
    ],
)
def test_build_gives_the_reason_a_question_is_refused(kind, question, lines, values, reason):
    with pytest.raises(ValueError, match=reason):
        questions.build(Draft(kind, question, lines, values))


def test_next_name_fills_the_first_gap():
    assert questions.next_name(["emotion", "mine-1", "mine-3"]) == "mine-2"
    assert questions.next_name([]) == "mine-1"


def test_the_store_holds_no_questions_before_the_first_is_saved(tmp_path):
    assert questions.Store(tmp_path / "data" / "questions.json").load() == {}


@example(Draft(Kind.SCORE, "Q", ("low", "high"), "1.0000001 1.0000002"))
@given(drafts)
def test_a_question_that_was_built_is_kept_between_runs(draft):
    try:
        request = questions.build(draft)
    except ValueError:
        reject()
    with tempfile.TemporaryDirectory() as folder:
        store = questions.Store(Path(folder) / "questions.json")
        store.save({"mine-1": request})
        assert store.load() == {"mine-1": request}


@example(
    {
        "mine-1": {
            "task": "score",
            "question": "Q",
            "criteria": ["a", "b"],
            "score_values": [1, 10**400],
        }
    }
)
@given(st.dictionaries(st.text(), st.dictionaries(fields, json_values), max_size=3))
def test_a_file_that_holds_anything_under_questions_is_read_or_reported(saved):
    with tempfile.TemporaryDirectory() as folder:
        store = questions.Store(Path(folder) / "questions.json")
        store.path.write_text(json.dumps({"questions": saved}))
        with contextlib.suppress(PlaygroundError):
            store.load()


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[]",
        "{}",
        '{"questions": [1]}',
        '{"questions": {"mine-1": {"task": "choice"}}}',
        '{"questions": {"mine-1": {"task": "essay", "question": "Q"}}}',
    ],
    ids=["garbage", "a-list", "no-questions", "listed-questions", "no-question", "unknown-kind"],
)
def test_a_file_that_holds_no_questions_is_reported(tmp_path, text):
    store = questions.Store(tmp_path / "questions.json")
    store.path.write_text(text)
    with pytest.raises(PlaygroundError, match="is not a questions file"):
        store.load()


def test_a_saved_question_is_titled_by_itself_and_has_no_examples():
    request = questions.build(Draft(Kind.SCORE, "How clear?", ("low", "mid", "high")))
    summary = questions.summaries({"mine-1": request})["mine-1"]
    assert (summary.title, summary.own, summary.examples) == ("How clear?", True, ())
    assert summary.answers == Score(("low", "mid", "high"), 1, 3)
    assert summary.request == request


@pytest.mark.parametrize(
    ("kind", "allowed"),
    [(Kind.CHOICE, questions.OPTION_COUNTS), (Kind.SCORE, questions.LEVEL_COUNTS)],
    ids=["choice", "score"],
)
def test_the_limits_shown_are_the_ones_enforced(kind, allowed):
    def lines(count):
        return tuple(f"line {n}" for n in range(count))

    for count in (allowed.start, allowed.stop - 1):
        questions.build(Draft(kind, "Q", lines(count)))
    for count in (allowed.start - 1, allowed.stop):
        with pytest.raises(ValueError, match=f"{allowed.start} to {allowed.stop - 1}"):
            questions.build(Draft(kind, "Q", lines(count)))


def test_your_questions_are_kept_ahead_of_the_catalog_and_dropped_by_name():
    catalog = {"emotion": Summary(title="Emotion", answers=Choice(()))}
    first = questions.build(Draft(Kind.NOUL, "Is it laughter?"))
    second = questions.build(Draft(Kind.NOUL, "Is it music?"))
    tasks = questions.kept(questions.kept(catalog, "mine-1", first), "mine-2", second)
    assert list(tasks) == ["mine-1", "mine-2", "emotion"]
    assert questions.requests(tasks) == {"mine-1": first, "mine-2": second}
    assert questions.kept(tasks, "mine-1", second)["mine-1"].question == "Is it music?"
    assert list(questions.dropped(tasks, "mine-1")) == ["mine-2", "emotion"]
