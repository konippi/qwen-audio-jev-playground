from itertools import count, takewhile

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from qwen_audio_jev_playground.keyboard import TICK_S, KeyRepeat
from qwen_audio_jev_playground.tui.push_to_talk import (
    MIN_HOLD_S,
    Effect,
    PushToTalk,
    TalkState,
    release_gap,
    tap_window,
)

MACOS_FASTEST = KeyRepeat(delay=0.225, interval=0.03)
MACOS_DEFAULT = KeyRepeat()
repeats = st.builds(
    KeyRepeat,
    delay=st.integers(15, 120).map(lambda ticks: ticks * TICK_S),
    interval=st.integers(2, 120).map(lambda ticks: ticks * TICK_S),
)
events = st.sampled_from(
    [
        lambda key, t, can_start: key.press(t, can_start=can_start),
        lambda key, t, can_start: key.tap(t, can_start=can_start),
        lambda key, t, can_start: key.release(t),
        lambda key, t, can_start: key.tick(t),
        lambda key, t, can_start: key.cancel(),
    ]
)


def run(repeat, presses, until, *, can_start=True):
    """The effects and final mode after `presses`, settled at `until`."""
    key = PushToTalk(repeat)
    effects = [key.press(t, can_start=can_start) for t in presses]
    effects.append(key.tick(until))
    return [e for e in effects if e], key.state


@example(KeyRepeat(0.375, 0.45), 2.0)
@given(repeats, st.floats(0, 5))
def test_a_key_talks_while_it_is_down_and_sends_once_up_if_it_was_held(repeat, seconds):
    presses = [0.0, *takewhile(lambda t: t < seconds, count(repeat.delay, repeat.interval))]
    still_down = presses[-1] + (repeat.interval if presses[1:] else repeat.delay)
    assert run(repeat, presses, still_down)[0] == [Effect.START]
    assert run(repeat, presses, still_down + 60) == (
        ([Effect.START, Effect.SEND], TalkState.IDLE)
        if presses[1:] and still_down >= MIN_HOLD_S
        else ([Effect.START], TalkState.LOCKED)
    )


@given(repeats, st.lists(st.tuples(events, st.floats(0, 3), st.booleans())))
def test_whatever_happens_a_recording_starts_only_when_idle_and_is_sent_only_once(repeat, steps):
    key, now = PushToTalk(repeat), 0.0
    for event, wait, can_start in steps:
        now += wait
        idle = key.state is TalkState.IDLE
        match event(key, now, can_start):
            case Effect.START:
                assert (idle, can_start, key.state is TalkState.IDLE) == (True, True, False)
            case Effect.SEND:
                assert (idle, key.state is TalkState.IDLE) == (False, True)


@pytest.mark.parametrize("repeat", [MACOS_FASTEST, MACOS_DEFAULT], ids=["fastest", "default"])
def test_a_tap_records_until_the_next_tap(repeat):
    assert run(repeat, [0.0], tap_window(repeat) / 2) == ([Effect.START], TalkState.DECIDING)
    assert run(repeat, [0.0], 1.0) == ([Effect.START], TalkState.LOCKED)
    assert run(repeat, [0.0, 3.0], 3.01) == ([Effect.START, Effect.SEND], TalkState.IDLE)


def test_a_tap_from_the_footer_starts_when_allowed_and_then_sends():
    key = PushToTalk(MACOS_DEFAULT)
    assert key.tap(0.0, can_start=False) is None
    assert (key.tap(0.0, can_start=True), key.state) == (Effect.START, TalkState.LOCKED)
    assert (key.tap(0.1, can_start=False), key.state) == (Effect.SEND, TalkState.IDLE)


def test_a_press_after_an_unnoticed_release_only_ends_the_hold(held):
    presses = held(0.0, 2.0, MACOS_DEFAULT)
    assert run(MACOS_DEFAULT, [*presses, presses[-1] + 1.0], presses[-1] + 1.0) == (
        [Effect.START, Effect.SEND],
        TalkState.IDLE,
    )


def test_holding_the_stopping_tap_does_not_start_again(held):
    presses = [0.0, *held(3.0, 2.0, MACOS_DEFAULT)]
    assert run(MACOS_DEFAULT, presses, 6.0) == ([Effect.START, Effect.SEND], TalkState.IDLE)


def test_a_key_held_while_busy_must_be_pressed_again(held):
    key = PushToTalk(MACOS_DEFAULT)
    presses = held(0.0, 2.0, MACOS_DEFAULT)
    assert [key.press(t, can_start=False) for t in presses] == [None] * len(presses)
    assert key.press(presses[-1] + MACOS_DEFAULT.interval, can_start=True) is None
    assert key.press(presses[-1] + 1.0, can_start=True) is Effect.START


def test_without_key_repeat_every_press_is_a_tap():
    no_repeat = KeyRepeat(delay=60.0, interval=60.0)
    assert run(no_repeat, [0.0, 2.0], 2.01) == ([Effect.START, Effect.SEND], TalkState.IDLE)


def test_cancelling_keeps_ignoring_the_held_key():
    key = PushToTalk(MACOS_DEFAULT)
    assert key.press(0.0, can_start=True) is Effect.START
    key.cancel()
    assert (key.press(MACOS_DEFAULT.delay, can_start=True), key.state) == (None, TalkState.IDLE)


@pytest.mark.parametrize(
    ("repeat", "gap", "window"),
    [
        (MACOS_FASTEST, 0.2, 0.4),
        (MACOS_DEFAULT, 0.27, 0.525),
        (KeyRepeat(1.8, 0.09), 0.27, 1.95),
        (KeyRepeat(60.0, 60.0), 60.15, 1.95),
    ],
    ids=["fastest", "default", "slowest", "no-repeat"],
)
def test_the_windows_follow_the_repeat_pace_within_bounds(repeat, gap, window):
    assert (release_gap(repeat), tap_window(repeat)) == pytest.approx((gap, window))


def test_a_reported_release_ends_a_hold_and_its_repeats_are_ignored(held):
    key = PushToTalk(MACOS_DEFAULT)
    assert key.release(-1.0) is None
    presses = held(0.0, 2.0, MACOS_DEFAULT)
    assert [key.press(t, can_start=True) for t in presses] == [Effect.START] + [None] * (
        len(presses) - 1
    )
    assert (key.tick(10.0), key.state) == (None, TalkState.HOLDING)
    assert (key.release(10.0), key.state) == (Effect.SEND, TalkState.IDLE)


@pytest.mark.parametrize(
    ("seconds", "effect", "mode"),
    [
        (MIN_HOLD_S - 0.01, None, TalkState.LOCKED),
        (MIN_HOLD_S, Effect.SEND, TalkState.IDLE),
    ],
)
def test_a_reported_release_tells_a_tap_from_a_hold_by_its_length(seconds, effect, mode):
    key = PushToTalk(MACOS_DEFAULT)
    key.press(0.0, can_start=True)
    assert (key.release(seconds), key.state) == (effect, mode)


def test_the_first_reported_release_replaces_inference():
    key = PushToTalk(MACOS_DEFAULT)
    key.press(0.0, can_start=True)
    assert (key.release(0.1), key.exact, key.state) == (None, True, TalkState.LOCKED)
    assert (key.press(0.15, can_start=True), key.state) == (Effect.SEND, TalkState.IDLE)
    assert key.release(0.2) is None


def test_a_press_long_after_an_unseen_release_is_fresh():
    key = PushToTalk(MACOS_DEFAULT)
    key.release(-1.0)
    key.press(0.0, can_start=False)
    assert key.press(tap_window(MACOS_DEFAULT) / 2, can_start=True) is None
    assert key.press(tap_window(MACOS_DEFAULT) * 2, can_start=True) is Effect.START


def test_cancelling_a_reported_hold_ignores_the_rest_of_it():
    key = PushToTalk(MACOS_DEFAULT)
    key.release(-1.0)
    key.press(0.0, can_start=True)
    key.cancel()
    assert key.press(MACOS_DEFAULT.delay, can_start=True) is None
    assert (key.release(1.0), key.state) == (None, TalkState.IDLE)


def test_a_tick_is_due_only_while_a_repeat_is_awaited(held):
    key = PushToTalk(MACOS_DEFAULT)
    assert key.due is None
    key.press(0.0, can_start=True)
    assert key.due == pytest.approx(tap_window(MACOS_DEFAULT))
    presses = held(0.0, 2.0, MACOS_DEFAULT)
    for t in presses[1:]:
        key.press(t, can_start=True)
    due = presses[-1] + release_gap(MACOS_DEFAULT)
    assert key.due == pytest.approx(due)
    assert key.tick(due) is None
    assert (key.tick(due + 0.001), key.due) == (Effect.SEND, None)


def test_no_tick_is_due_once_releases_are_reported():
    key = PushToTalk(MACOS_DEFAULT)
    key.release(-1.0)
    key.press(0.0, can_start=True)
    assert (key.state, key.due) == (TalkState.DECIDING, None)
