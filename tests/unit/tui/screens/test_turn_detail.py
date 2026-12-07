from dataclasses import replace

from rich.text import Text

from qwen_audio_jev_playground.tasks import asked
from qwen_audio_jev_playground.tui.screens.turn_detail import TurnDetail
from qwen_audio_jev_playground.tui.turns import Answer, Ask, Turn
from qwen_audio_jev_playground.tui.widgets import AnswerPanel, QuestionPanel


async def test_a_turn_reads_as_it_was_asked_and_answered_until_escape(host, tasks, verdict, plain):
    question = asked(tasks["emotion"], 1)
    turn = Turn(Ask("emotion", 1), question, Answer(verdict))
    app = host(TurnDetail(turn))
    async with app.run_test() as pilot:
        await pilot.pause()
        panel = app.screen.query_one(AnswerPanel)
        assert "Which emotion in clip 2?" in plain(app.screen.query_one(QuestionPanel).content)
        assert panel.turn == turn
        assert app.screen.query_one("Vertical").border_title.endswith(" · emotion · example 2 ")
        await pilot.press("escape")
        await pilot.pause()
    assert app.results == [None]


async def test_a_question_in_brackets_is_titled_as_it_was_typed(host, tasks, verdict):
    own = replace(tasks["emotion"], title="[/] [noise]", own=True)
    app = host(TurnDetail(Turn(Ask("mine-1"), own, Answer(verdict))))
    async with app.run_test() as pilot:
        await pilot.pause()
        title = Text.from_markup(app.screen.query_one("Vertical").border_title).plain
        assert title.endswith(" · [/] [noise] ")
