import pytest

from qwen_audio_jev_playground.tui.widgets import QuestionPanel


@pytest.mark.parametrize(
    ("task", "shown"),
    [
        ("emotion", "Picks one of neutral · happy"),
        ("sarcasm", "Answers yes or no"),
        ("intelligibility", "Rates from Poor to Good"),
    ],
)
async def test_the_title_question_and_what_may_be_answered_show(host, tasks, plain, task, shown):
    panel = QuestionPanel()
    async with host(panel).run_test():
        panel.show(tasks[task])
        lines = [line.rstrip() for line in plain(panel.content).splitlines()]
        assert lines == [tasks[task].title, tasks[task].question, shown]
