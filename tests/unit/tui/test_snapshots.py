from datetime import datetime

import pytest
from textual.widgets import Input

from qwen_audio_jev_playground import questions
from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.tui import turns
from qwen_audio_jev_playground.tui.widgets import AnswerPanel, LevelMeter

SIZE = (100, 32)
MINE = {
    "mine-1": questions.build(questions.Draft(Kind.SCORE, "How clear am I?", ("mumbled", "clear")))
}


class Noon(datetime):
    """A clock that always reads noon."""

    @classmethod
    def now(cls, tz=None):
        return cls(2026, 1, 1, 12)


@pytest.fixture(autouse=True)
def _still_clocks(monkeypatch, clock):
    """Freeze the times the screen shows and the cursor that blinks."""
    monkeypatch.setattr(turns, "datetime", Noon)
    monkeypatch.setattr(Input, "_toggle_cursor", lambda self: None)


@pytest.fixture
def ready(until, loaded, settle):
    """Wait for the model, press `keys`, then let the screen settle."""

    def after(*keys, done=lambda app: True):
        async def run(pilot):
            await loaded(pilot)
            await pilot.press(*keys)
            await until(pilot, lambda: done(pilot.app))
            await settle(pilot)

        return run

    return after


def answered(app):
    return app.screen.query_one(AnswerPanel).turn is not None


SCENES = {
    "ready": ((), {}),
    "help": (("question_mark",), {}),
    "search": (("slash", *"sarc"), {}),
    "example_answered": (("enter", "down", "down", "enter"), {"done": answered}),
    "history_browsed": (("enter", "down", "enter", "h"), {"done": answered}),
    "turn_read": (("enter", "down", "enter", "h", "enter"), {"done": answered}),
    "voice_selected": (("enter",), {}),
    "microphone_picker": (("d",), {}),
    "new_question": (("n",), {}),
    "new_yes_or_no": (("n", "right"), {}),
    "new_score": (("n", "right", "right"), {}),
    "refused_question": (("n", "tab", "Q", "enter"), {}),
}


@pytest.mark.parametrize("keys", SCENES.values(), ids=SCENES.keys())
def test_scene(snap_compare, playground, ready, keys):
    press, waits = keys
    assert snap_compare(playground(), terminal_size=SIZE, run_before=ready(*press, **waits))


def test_recording(snap_compare, playground, ready, tap, until):
    async def run(pilot):
        await ready()(pilot)
        await tap(pilot, pilot.app.screen)
        await until(pilot, lambda: pilot.app.screen.query_one(LevelMeter).reading.level == 0.8)

    assert snap_compare(playground(), terminal_size=SIZE, run_before=run)


def test_editing_your_own_question(snap_compare, playground, ready):
    assert snap_compare(playground("mine-1", MINE), terminal_size=SIZE, run_before=ready("e"))


def test_deleting_your_own_question(snap_compare, playground, ready):
    assert snap_compare(
        playground("mine-1", MINE), terminal_size=SIZE, run_before=ready("e", "ctrl+d")
    )


def test_a_small_terminal(snap_compare, playground, ready):
    assert snap_compare(playground(), terminal_size=(80, 24), run_before=ready())


def test_a_form_in_a_small_terminal(snap_compare, playground, ready):
    assert snap_compare(
        playground(), terminal_size=(80, 20), run_before=ready("n", "right", "right")
    )
