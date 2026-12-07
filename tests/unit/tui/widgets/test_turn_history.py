import re
from dataclasses import replace

from rich.text import Text

from qwen_audio_jev_playground.answers import ChoiceResult
from qwen_audio_jev_playground.tui.turns import Answer, Ask, Failure, Turn
from qwen_audio_jev_playground.tui.widgets import TurnHistory


def add(history, turn):
    history.turns = (turn, *history.turns)


async def test_turns_are_timed_rows_from_the_newest(host, tasks, verdict, turns):
    history = TurnHistory()
    async with host(history).run_test():
        assert history.border_title == " History "
        add(history, Turn(Ask("emotion"), tasks["emotion"], Answer(verdict)))
        assert Text.from_markup(history.border_title).plain == " History · h "
        add(history, Turn(Ask("sarcasm", 0), tasks["sarcasm"], Failure("audio missing")))
        assert re.fullmatch(r"\d\d:\d\d:\d\d", history.get_row_at(0)[0].plain)
        assert turns(history) == [["sarcasm · example 1", "error"], ["emotion", "neutral"]]


async def test_the_cursor_shows_only_while_browsed_and_stays_on_the_turn_being_read(
    host, tasks, verdict
):
    history = TurnHistory()
    async with host(history).run_test() as pilot:
        history.blur()
        await pilot.pause()
        add(history, Turn(Ask("emotion"), tasks["emotion"], Answer(verdict)))
        add(history, Turn(Ask("sarcasm"), tasks["sarcasm"], Answer(verdict)))
        assert (history.show_cursor, history.cursor_row) == (False, 0)
        history.focus()
        await pilot.press("down")
        add(history, Turn(Ask("fluency"), tasks["sarcasm"], Answer(verdict)))
        assert (history.show_cursor, history.get_row_at(history.cursor_row)[1].plain) == (
            True,
            "emotion",
        )
        history.blur()
        await pilot.pause()
        add(history, Turn(Ask("emotion"), tasks["emotion"], Answer(verdict)))
        assert (history.show_cursor, history.cursor_row) == (False, 0)


async def test_enter_reports_the_turn_under_the_cursor(host, tasks, verdict):
    class Reader(host):
        def on_turn_history_opened(self, event):
            self.results.append(event.turn)

    history = TurnHistory()
    older = Turn(Ask("emotion"), tasks["emotion"], Answer(verdict))
    app = Reader(history)
    async with app.run_test() as pilot:
        history.turns = (Turn(Ask("sarcasm"), tasks["sarcasm"], Answer(verdict)), older)
        await pilot.press("down", "enter")
        await pilot.pause()
    assert app.results == [older]


async def test_a_question_in_brackets_is_listed_as_it_was_typed(host, tasks, turns):
    history = TurnHistory()
    own = replace(tasks["emotion"], title="[/] [noise]", own=True)
    async with host(history).run_test():
        add(history, Turn(Ask("mine-1"), own, Answer(ChoiceResult("[/]", (("[/]", 1.0),)))))
        assert turns(history) == [["[/] [noise]", "[/]"]]
