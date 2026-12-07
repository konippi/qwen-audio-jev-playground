from textual.widgets import Static

from qwen_audio_jev_playground.answers import Judgement
from qwen_audio_jev_playground.tui.hints import Hint
from qwen_audio_jev_playground.tui.turns import Answer, Ask, Failure, Turn
from qwen_audio_jev_playground.tui.widgets import (
    AnswerPanel,
    LevelMeter,
    QuestionPanel,
    RecordingTimer,
    TryPane,
    TurnHistory,
    VoiceRow,
)
from qwen_audio_jev_playground.tui.widgets.example_list import ExampleList


def rows(pane, plain):
    examples = pane.query_one(ExampleList)
    return [plain(option.prompt).split()[3:] for option in examples.options]


async def test_a_task_offers_your_voice_and_its_examples_and_the_level_reaches_the_meter(
    host, tasks, plain
):
    pane = TryPane()
    async with host(pane).run_test():
        pane.show_task("emotion", tasks["emotion"])
        assert pane.query_one(ExampleList).option_count == 3
        assert "Which emotion?" in plain(pane.query_one(QuestionPanel).content)
        meter, timer = pane.query_one(LevelMeter), pane.query_one(RecordingTimer)
        pane.recording = True
        meter.add(0.5)
        assert (meter.reading.level, timer.recording) == (0.5, True)
        pane.recording = False
        assert (meter.reading.level, timer.recording) == (0.0, False)


async def test_what_the_pane_is_told_reaches_the_widget_that_shows_it(
    host, tasks, verdict, turns, plain
):
    pane = TryPane()
    answered = Turn(Ask("emotion"), tasks["emotion"], Answer(verdict))
    failed = Turn(Ask("sarcasm", 0), tasks["sarcasm"], Failure("no clip"))
    async with host(pane).run_test():
        pane.show_task("sarcasm", tasks["sarcasm"])
        panel = pane.query_one(AnswerPanel)
        pane.turns = (failed, answered)
        assert turns(pane.query_one(TurnHistory)) == [
            ["sarcasm · example 1", "error"],
            ["emotion", "neutral"],
        ]
        assert panel.turn is None
        pane.progress = "Thinking"
        pane.answer = failed
        assert (panel.progress, panel.turn) == ("Thinking", failed)
        pane.hint = Hint.ANSWERING
        pane.device = "USB"
        assert str(pane.query_one("#hint", Static).content) == "Hold space to talk once answered"
        assert plain(pane.query_one(VoiceRow).render()).rstrip().endswith("USB · d")


async def test_each_example_of_the_task_on_show_is_marked_with_its_latest_answer(
    host, tasks, verdict, plain
):
    pane = TryPane()
    wrong = Turn(Ask("sarcasm", 0), tasks["sarcasm"], Answer(verdict, Judgement("no", False)))
    voice = Turn(Ask("emotion"), tasks["emotion"], Answer(verdict))
    unjudged = Turn(Ask("emotion", 1), tasks["emotion"], Answer(verdict, Judgement("3", None)))
    right = Turn(Ask("emotion", 1), tasks["emotion"], Answer(verdict, Judgement("neutral", True)))
    async with host(pane).run_test():
        pane.show_task("emotion", tasks["emotion"])
        pane.turns = (unjudged, voice, wrong)
        assert rows(pane, plain) == [[], ["said", "neutral,", "label", "3"], []]
        pane.turns = (right, *pane.turns)
        assert rows(pane, plain) == [[], ["✓", "neutral"], []]
        pane.show_task("sarcasm", tasks["sarcasm"])
        assert rows(pane, plain) == [["✗", "said", "neutral"]]
