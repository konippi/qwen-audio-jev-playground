import pytest
from textual import events
from textual.binding import Binding

from qwen_audio_jev_playground.tui.key_release import KeyReleased, KeyReleaseDriver
from qwen_audio_jev_playground.tui.push_to_talk import MIN_HOLD_S, TalkState


async def test_a_startup_failure_quits_with_the_error(playground, session, until):
    session.fail_start = "image missing"
    app = playground()
    async with app.run_test() as pilot:
        await until(pilot, lambda: app.return_value is not None)
    assert str(app.return_value) == "image missing"


async def test_quitting_stops_the_microphone(playground, microphones):
    app = playground()
    async with app.run_test() as pilot:
        await pilot.press("q")
    assert microphones.current.closed.is_set()


def test_the_app_reads_keys_with_releases(playground):
    assert playground().driver_class is KeyReleaseDriver


@pytest.mark.parametrize(
    ("after", "sent", "state"),
    [(2 * MIN_HOLD_S, True, TalkState.IDLE), (0.0, False, TalkState.LOCKED)],
    ids=["hold", "tap"],
)
async def test_a_reported_release_of_space_ends_a_hold_or_locks_a_tap(
    playground, session, until, loaded, after, sent, state
):
    app = playground()
    async with app.run_test() as pilot:
        await loaded(pilot)
        screen = app.screen
        press, release = events.Key("space", " "), KeyReleased("space")
        release.time = press.time + after
        app.post_message(KeyReleased("space"))  # An earlier release, so no repeat is awaited
        app.post_message(press)
        await pilot.pause()
        app.post_message(release)
        await until(pilot, lambda: screen.talk_state is state)
        if sent:
            await until(pilot, lambda: session.asked)
    assert bool(session.asked) is sent


async def test_releasing_another_key_leaves_the_talk_key_guessing(playground, loaded):
    app = playground()
    async with app.run_test() as pilot:
        await loaded(pilot)
        app.post_message(KeyReleased("a"))
        await pilot.pause()
        assert app.screen.push_to_talk.exact is False


def test_enter_is_named_in_words_like_the_other_keys(playground):
    shown = [playground().get_key_display(Binding(key, "act")) for key in ("enter", "escape", "up")]
    assert shown == ["enter", "esc", "↑"]
