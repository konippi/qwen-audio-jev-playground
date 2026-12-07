import pytest

from qwen_audio_jev_playground import container, questions, speaker, tasks
from qwen_audio_jev_playground.keyboard import KeyRepeat
from qwen_audio_jev_playground.microphone import Microphone
from qwen_audio_jev_playground.session import InferenceSession
from qwen_audio_jev_playground.tui.app import PlaygroundApp
from qwen_audio_jev_playground.tui.screens import MainScreen
from qwen_audio_jev_playground.tui.state import Phase
from qwen_audio_jev_playground.tui.widgets import AnswerPanel, TurnHistory

EMOTIONS = tasks.template("emotion")["criteria"]


@pytest.mark.usefixtures("model")
async def test_the_model_answers_a_recording_and_an_example_clip(playing, clip, until, tmp_path):
    path = clip()
    seconds = tasks.describe("emotion").examples[0].seconds
    with InferenceSession(container.Limits()) as session:
        main_screen = MainScreen(
            tasks=tasks.summaries(),
            task="emotion",
            session=session,
            devices=[],
            device=None,
            open_microphone=lambda device: Microphone(device, playing(path)),
            key_repeat=KeyRepeat(),
            store=questions.Store(tmp_path / "questions.json"),
            speaker=speaker.Speaker(),
        )
        app = PlaygroundApp(main_screen)
        async with app.run_test() as pilot:
            screen = app.screen
            assert isinstance(screen, MainScreen)
            await until(pilot, lambda: screen.loaded, within=120)
            await pilot.press("space")
            await pilot.pause(seconds)
            await pilot.press("space")
            history = screen.query_one(TurnHistory)
            await until(pilot, lambda: history.row_count == 1, within=60)
            _, task, answer = history.get_row_at(0)
            assert (task.plain, answer.plain in EMOTIONS) == ("emotion", True)

            await pilot.press("enter", "down", "enter")
            panel = screen.query_one(AnswerPanel)
            await until(
                pilot, lambda: history.row_count == 2 and screen.phase is Phase.IDLE, within=60
            )
            _, task, answer = history.get_row_at(0)
            assert (task.plain, answer.plain in EMOTIONS) == ("emotion · example 1", True)
            judgement = panel.turn.outcome.judgement
            assert judgement is not None
            assert judgement.expected == screen.offered["emotion"].examples[0].target
