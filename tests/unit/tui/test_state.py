from dataclasses import replace
from itertools import product

import pytest

from qwen_audio_jev_playground.tui.actions import KEYS, Action
from qwen_audio_jev_playground.tui.hints import Hint
from qwen_audio_jev_playground.tui.push_to_talk import TalkState
from qwen_audio_jev_playground.tui.state import Phase, Situation, allowed, hint, progress, shown

USUAL = Situation(
    phase=Phase.IDLE,
    own=False,
    loaded=True,
    hearing=True,
    pending=False,
    example=None,
    answered=False,
)


EVERY = [
    Situation(
        phase=phase,
        own=own,
        loaded=loaded,
        hearing=hearing,
        pending=pending,
        example=example,
        answered=answered,
    )
    for phase in Phase
    for example in (None, 0)
    for own, loaded, hearing, pending, answered in product((False, True), repeat=5)
]


def now(phase=Phase.IDLE, **known):
    return replace(USUAL, phase=phase, **known)


@pytest.mark.parametrize(
    ("action", "phase", "own", "expected"),
    [
        (Action.NEW_QUESTION, Phase.IDLE, False, True),
        (Action.NEW_QUESTION, Phase.ANSWERING, False, False),
        (Action.EDIT_QUESTION, Phase.IDLE, True, True),
        (Action.EDIT_QUESTION, Phase.IDLE, False, False),
        (Action.EDIT_QUESTION, Phase.RECORDING, True, False),
    ],
    ids=[
        "new-while-idle",
        "new-while-answering",
        "edit-own",
        "edit-catalog-task",
        "edit-own-while-recording",
    ],
)
def test_your_questions_can_be_written_while_idle_and_only_yours_edited(
    action, phase, own, expected
):
    assert allowed(action, now(phase, own=own)) is expected


@pytest.mark.parametrize(
    ("action", "phase", "expected"),
    [
        (Action.TALK, Phase.IDLE, True),
        (Action.TALK, Phase.ANSWERING, False),
        (Action.TALK, Phase.RECORDING, True),
        (Action.CANCEL, Phase.IDLE, False),
        (Action.CANCEL, Phase.RECORDING, True),
        (Action.HOME, Phase.IDLE, True),
        (Action.HOME, Phase.ANSWERING, False),
        (Action.PICK_MICROPHONE, Phase.IDLE, True),
        (Action.PICK_MICROPHONE, Phase.ANSWERING, False),
        (Action.SEARCH, Phase.RECORDING, False),
        (Action.HELP, Phase.ANSWERING, True),
    ],
)
def test_allowed(action, phase, expected):
    assert allowed(action, now(phase)) is expected


@pytest.mark.parametrize(
    ("action", "phase", "example", "loaded", "expected"),
    [
        (Action.RUN, Phase.IDLE, 0, True, True),
        (Action.RUN, Phase.IDLE, 0, False, False),
        (Action.RUN, Phase.ANSWERING, 0, True, False),
        (Action.RUN, Phase.IDLE, None, False, True),
        (Action.RUN, Phase.RECORDING, None, True, True),
        (Action.RUN, Phase.ANSWERING, None, True, False),
        (Action.LISTEN, Phase.IDLE, 0, True, True),
        (Action.LISTEN, Phase.ANSWERING, 0, True, True),
        (Action.LISTEN, Phase.RECORDING, 0, True, False),
        (Action.LISTEN, Phase.IDLE, None, True, False),
    ],
)
def test_enter_runs_the_highlighted_input_and_p_plays_an_example(
    action, phase, example, loaded, expected
):
    assert allowed(action, now(phase, loaded=loaded, example=example)) is expected


@pytest.mark.parametrize(
    ("action", "phase", "expected"),
    [
        (Action.TALK, Phase.ANSWERING, None),
        (Action.RUN, Phase.ANSWERING, None),
        (Action.CANCEL, Phase.IDLE, False),
        (Action.LISTEN, Phase.IDLE, False),
        (Action.HOME, Phase.RECORDING, False),
    ],
)
def test_what_is_refused_is_greyed_out_unless_it_never_applies_here(action, phase, expected):
    assert shown(action, now(phase)) is expected


@pytest.mark.parametrize(
    ("phase", "answered", "expected"),
    [
        (Phase.IDLE, False, False),
        (Phase.IDLE, True, True),
        (Phase.ANSWERING, True, True),
        (Phase.RECORDING, True, False),
    ],
    ids=["nothing-yet", "idle", "answering", "recording"],
)
def test_the_history_is_browsed_once_there_is_a_turn_and_not_while_recording(
    phase, answered, expected
):
    assert allowed(Action.HISTORY, now(phase, answered=answered)) is expected


def test_a_recording_waiting_for_the_model_can_be_dropped_but_not_left():
    waiting = now(loaded=False, pending=True)
    assert allowed(Action.CANCEL, waiting)
    assert not allowed(Action.HOME, waiting)


@pytest.mark.parametrize(("phase", "expected"), [(Phase.IDLE, False), (Phase.RECORDING, True)])
def test_a_deaf_microphone_only_stops(phase, expected):
    assert allowed(Action.TALK, now(phase, hearing=False)) is expected


@pytest.mark.parametrize(
    ("situation", "talk", "expected"),
    [
        (now(Phase.RECORDING), TalkState.DECIDING, Hint.DECIDING),
        (now(Phase.RECORDING), TalkState.HOLDING, Hint.HOLDING),
        (now(Phase.RECORDING), TalkState.LOCKED, Hint.LOCKED),
        (now(Phase.ANSWERING), TalkState.IDLE, Hint.ANSWERING),
        (now(), TalkState.IDLE, Hint.START),
        (now(loaded=False, pending=True), TalkState.IDLE, Hint.KEPT),
        (now(hearing=False, pending=True), TalkState.IDLE, Hint.DEAF),
    ],
    ids=["deciding", "holding", "locked", "answering", "idle", "kept", "microphone-stopped"],
)
def test_the_hint_says_what_works_with_your_voice(situation, talk, expected):
    assert hint(situation, talk) is expected


@pytest.mark.parametrize(
    ("situation", "expected"),
    [
        (now(Phase.ANSWERING), "Thinking"),
        (now(loaded=False), None),
    ],
    ids=["answering", "loading"],
)
def test_progress_is_only_about_the_answer_that_is_awaited(situation, expected):
    assert progress(situation) == expected


@pytest.mark.parametrize("key", sorted(set(KEYS.values())))
def test_a_key_never_means_two_things_at_once(key):
    actions = [action for action in Action if KEYS[action] == key]
    assert all(sum(allowed(action, situation) for action in actions) <= 1 for situation in EVERY)


@pytest.mark.parametrize("action", Action)
def test_the_footer_offers_an_action_exactly_when_it_is_allowed(action):
    for situation in EVERY:
        assert (shown(action, situation) is True) is allowed(action, situation)
