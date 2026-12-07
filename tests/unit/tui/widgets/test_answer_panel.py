import pytest

from qwen_audio_jev_playground.answers import ChoiceResult, Judgement, ScoreResult, YesOrNoResult
from qwen_audio_jev_playground.tui.turns import Answer, Ask, Failure, Turn
from qwen_audio_jev_playground.tui.widgets import AnswerPanel

CHOICE = ChoiceResult("happy", (("happy", 0.6), ("neutral", 0.4)))
YES = YesOrNoResult(0.82)
SCORE = ScoreResult(2.4, (("Poor", 0.1), ("Fair", 0.4), ("Good", 0.5)))


def answer(panel, task, verdict, judgement=None):
    panel.turn = Turn(Ask(""), task, Answer(verdict, judgement))


def fail(panel, task, message):
    panel.turn = Turn(Ask(""), task, Failure(message))


def lines(rendered):
    return [line.rstrip() for line in rendered.splitlines()]


async def test_before_an_answer_it_says_there_is_none(host, plain):
    panel = AnswerPanel()
    async with host(panel).run_test():
        assert lines(plain(panel.render())) == ["No answer yet"]


async def test_while_the_model_is_busy_it_spins_beside_what_it_does(host, tasks, plain):
    panel = AnswerPanel()
    async with host(panel).run_test():
        panel.progress = "Thinking"
        assert lines(plain(panel.render())) == ["⠋ Thinking"]
        answer(panel, tasks["emotion"], CHOICE)
        assert "Thinking" not in plain(panel.render())
        panel.progress = None
        panel.turn = None
        assert lines(plain(panel.render())) == ["No answer yet"]


@pytest.mark.parametrize(
    ("task", "verdict", "shown"),
    [
        ("emotion", CHOICE, ["happy  0.600", "neutral", "0.400"]),
        ("sarcasm", YES, ["Likely yes", "0.820", "No ─", "●", "─ Yes"]),
        ("intelligibility", SCORE, ["2.4 / 3", "most likely Good", "1 ─", "─ 3", "Fair"]),
    ],
    ids=["choice", "yes-or-no", "score"],
)
async def test_each_kind_of_answer_has_its_own_shape(host, tasks, plain, task, verdict, shown):
    panel = AnswerPanel()
    async with host(panel).run_test():
        answer(panel, tasks[task], verdict)
        rendered = plain(panel.render())
        assert all(part in rendered for part in shown)


@pytest.mark.parametrize(
    ("judgement", "shown"),
    [
        (Judgement("happy", True), "Expected happy  ✓"),
        (Judgement("neutral", False), "Expected neutral  ✗"),
        (Judgement("3.42", None), "Expected 3.42"),
    ],
    ids=["right", "wrong", "unjudged"],
)
async def test_an_example_answer_shows_the_label_under_the_headline(
    host, tasks, plain, judgement, shown
):
    panel = AnswerPanel()
    async with host(panel).run_test():
        answer(panel, tasks["emotion"], CHOICE, judgement)
        assert lines(plain(panel.render()))[1] == shown
        answer(panel, tasks["emotion"], CHOICE)
        assert "Expected" not in plain(panel.render())


async def test_choice_bars_are_in_the_theme_secondary(host, tasks, truecolor, foreground):
    panel = AnswerPanel()
    app = host(panel)
    async with app.run_test() as pilot:
        answer(panel, tasks["emotion"], CHOICE)
        for theme in ("textual-dark", "nord"):
            app.theme = theme
            await pilot.pause()
            assert foreground(app.theme_variables["secondary"]) in truecolor(panel.render())


async def test_clearing_drops_the_answer_and_the_error(host, tasks, verdict, plain):
    panel = AnswerPanel()
    async with host(panel).run_test():
        answer(panel, tasks["emotion"], verdict)
        panel.turn = None
        assert lines(plain(panel.render())) == ["No answer yet"]
        fail(panel, tasks["emotion"], "audio missing")
        panel.turn = None
        assert not panel.has_class("-error")


async def test_an_error_replaces_the_verdict_until_the_next_one(host, tasks, verdict):
    panel = AnswerPanel()
    async with host(panel).run_test():
        answer(panel, tasks["emotion"], verdict)
        fail(panel, tasks["emotion"], "audio missing")
        assert str(panel.render()) == "audio missing"
        assert panel.has_class("-error")
        answer(panel, tasks["emotion"], verdict)
        assert not panel.has_class("-error")


async def test_an_option_in_brackets_reads_as_it_was_typed(host, tasks, plain):
    panel = AnswerPanel()
    async with host(panel).run_test():
        answer(panel, tasks["emotion"], ChoiceResult("[/]", (("[/]", 0.6), ("[noise]", 0.4))))
        assert all(option in plain(panel.render()) for option in ("[/]  0.600", "[noise]"))
