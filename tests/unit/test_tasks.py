import pytest

from qwen_audio_jev_playground import tasks
from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.tasks import Choice

ONE_RECORDING_CANNOT_ANSWER = ["speaker_verification", "streaming_vad", "streaming_snr"]


@pytest.fixture(scope="module")
def offered():
    """Every task the playground offers, read once since it opens each example clip."""
    return tasks.summaries()


def test_the_playground_offers_only_tasks_one_recording_can_answer(offered):
    assert "emotion" in offered
    assert offered.keys().isdisjoint(ONE_RECORDING_CANNOT_ANSWER)


@pytest.mark.parametrize("task", ONE_RECORDING_CANNOT_ANSWER)
def test_a_task_one_recording_cannot_answer_is_refused(task):
    with pytest.raises(ValueError, match="needs a stream or several recordings"):
        tasks.template(task)


def test_a_summary_carries_the_question_and_what_may_be_answered(offered):
    assert offered["emotion"].answers.options[:2] == ("anger", "disgust")
    assert offered["sarcasm"].answers == tasks.YesOrNo()
    assert (offered["quality"].answers.low, offered["quality"].answers.high) == (1, 5)
    assert offered["fluency"].answers.levels[-1] == "10"
    assert [offered[name].kind for name in ("emotion", "sarcasm", "quality")] == list(Kind)
    assert offered["quality"].question.startswith("Rate")


def test_the_sdk_name_of_the_recording_reads_as_the_audio(offered):
    request = {"task": Kind.NOUL, "question": "Does audio_0 contain a person speaking?"}
    assert (
        tasks.summarize(request, "Speech").question == "Does the audio contain a person speaking?"
    )
    assert "audio_0" not in "".join(task.question for task in offered.values())


def test_a_summary_carries_the_bundled_examples_with_their_labels(offered):
    first = offered["emotion"].examples[0]
    assert len(offered["emotion"].examples) == 5
    assert (first.target, first.source) == ("anger", "CREMA-D")
    assert 0 < first.seconds < 10
    assert "audio" not in first.request
    assert tasks.clip(first.clip).is_file()
    assert offered["intelligibility"].examples == ()


def test_an_example_asks_its_own_question_and_a_recording_the_task_s(offered):
    task = offered["speech_understanding"]
    assert tasks.asked(task, None) is task
    asked = tasks.asked(task, 1)
    assert asked.answers == Choice(tuple(task.examples[1].request["criteria"])) != task.answers


def test_a_clip_outside_the_examples_is_refused():
    with pytest.raises(ValueError, match="leaves"):
        tasks.clip("../../pyproject.toml")
