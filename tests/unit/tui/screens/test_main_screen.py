import threading
import time

import pytest
from textual import events
from textual.notifications import Notify
from textual.widgets import HelpPanel, Input, OptionList, Static

from qwen_audio_jev_playground import answers, questions
from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.tui.messages import MicrophoneFailed
from qwen_audio_jev_playground.tui.metering import Reading
from qwen_audio_jev_playground.tui.push_to_talk import TalkState
from qwen_audio_jev_playground.tui.screens.question_form import QuestionForm
from qwen_audio_jev_playground.tui.screens.turn_detail import TurnDetail
from qwen_audio_jev_playground.tui.state import Phase, Recording
from qwen_audio_jev_playground.tui.turns import Failure
from qwen_audio_jev_playground.tui.widgets import (
    AnswerPanel,
    LevelMeter,
    QuestionPanel,
    RecordingTimer,
    TaskList,
    TaskPicker,
    TryPane,
    TurnHistory,
)
from qwen_audio_jev_playground.tui.widgets.example_list import ExampleList
from qwen_audio_jev_playground.tui.widgets.voice_row import VoiceRow

LAUGHTER = {"mine-1": questions.build(questions.Draft(Kind.NOUL, "Is it laughter?"))}


def notified(messages):
    return [message.notification for message in messages if isinstance(message, Notify)]


@pytest.fixture
def screen(main_screen):
    return main_screen()


async def test_a_tapped_recording_asks_the_highlighted_task(
    host, screen, session, until, loaded, tap, speech, plain, turns
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("down")
        await tap(pilot, screen)
        assert (screen.phase, screen.talk_state) == (Phase.RECORDING, TalkState.LOCKED)
        assert plain(screen.query_one(VoiceRow).render()).startswith("⏺ Recording")
        assert str(screen.query_one("#hint", Static).content) == "Tap space to send · esc cancels"
        assert screen.query_one(TaskPicker).disabled
        assert "Is it sarcastic?" in str(screen.query_one(QuestionPanel).content.renderables[1])
        await until(pilot, lambda: screen.query_one(LevelMeter).reading.level == 0.8)
        timer = screen.query_one(RecordingTimer)
        assert timer.recording
        await pilot.press("space")
        await until(pilot, lambda: turns(screen.query_one(TurnHistory)))
        assert turns(screen.query_one(TurnHistory))[0] == ["sarcasm", "neutral"]
        assert not timer.recording
        assert plain(screen.query_one(VoiceRow).render()).startswith("⏺ Record your voice")
    assert session.asked == [("sarcasm", speech)]


async def test_enter_opens_the_task_and_runs_the_highlighted_example(
    host, screen, session, until, loaded, turns
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("enter")
        assert isinstance(screen.focused, VoiceRow)
        assert session.asked == []
        await pilot.press("down", "down", "enter")
        panel = screen.query_one(AnswerPanel)
        await until(pilot, lambda: panel.turn is not None)
        assert panel.turn.question.question == "Which emotion in clip 2?"
        assert panel.turn.outcome.judgement == answers.Judgement("happy", False)
        assert turns(screen.query_one(TurnHistory))[0] == ["emotion · example 2", "neutral"]
        assert screen.phase is Phase.IDLE
        await pilot.press("escape")
        assert isinstance(screen.focused, TaskList)
    assert session.asked == [("emotion-2", "audios/2.wav")]


async def test_the_question_follows_the_highlighted_input_and_a_new_task_starts_on_your_voice(
    host, screen, loaded
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        question = screen.query_one(QuestionPanel)
        await pilot.press("enter", "down")
        assert (screen.example, str(question.content.renderables[1])) == (
            0,
            "Which emotion in clip 1?",
        )
        await pilot.press("escape", "down")
        assert (screen.selected, screen.example) == ("sarcasm", None)


async def test_p_plays_the_highlighted_example_until_a_recording_starts(
    host, screen, speaker, loaded, tap, until
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("enter", "p")
        assert speaker.played == []
        await pilot.press("down", "p")
        await until(pilot, lambda: speaker.playing)
        assert speaker.played[-1].as_posix().endswith("examples/audios/1.wav")
        await tap(pilot, screen)
        assert (speaker.playing, screen.query_one(AnswerPanel).turn) == (False, None)
        assert (screen.example, isinstance(screen.focused, VoiceRow)) == (None, True)


@pytest.mark.parametrize(
    ("trigger", "label"), [("microphone", "emotion"), ("example", "emotion · example 1")]
)
async def test_a_failure_is_shown_in_the_answer_and_listed(
    host, screen, session, until, loaded, tap, turns, trigger, label
):
    session.fail = "audio missing"
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        if trigger == "microphone":
            await tap(pilot, screen)
            await pilot.press("space")
        else:
            await pilot.press("enter", "down", "enter")
        await until(pilot, lambda: session.asked and screen.phase is Phase.IDLE)
        panel = screen.query_one(AnswerPanel)
        assert panel.turn.outcome == Failure("audio missing")
        assert turns(screen.query_one(TurnHistory)) == [[label, "error"]]


async def test_a_listed_turn_opens_to_be_read_in_full_and_closes_back_to_the_history(
    host, screen, until, loaded
):
    app = host(screen)
    async with app.run_test() as pilot:
        await loaded(pilot)
        await pilot.press("h")
        assert isinstance(screen.focused, TaskList)
        await pilot.press("enter", "down", "down", "enter")
        await until(pilot, lambda: screen.phase is Phase.IDLE and screen.example == 1)
        await pilot.press("up", "h")
        history = screen.query_one(TurnHistory)
        assert screen.focused is history
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, TurnDetail)
        read = app.screen.query_one(AnswerPanel)
        assert (read.turn.question.question, read.turn.outcome.judgement.expected) == (
            "Which emotion in clip 2?",
            "happy",
        )
        await pilot.press("escape")
        await pilot.pause()
        assert screen.focused is history
        await pilot.press("escape")
        assert isinstance(screen.focused, TaskList)


async def test_enter_on_your_voice_starts_and_sends_a_recording(
    host, main_screen, session, until, loaded, speech
):
    screen = main_screen("intelligibility")
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("enter")
        assert screen.query_one(ExampleList).option_count == 0
        await pilot.press("enter")
        await until(pilot, lambda: screen.talk_state is TalkState.LOCKED)
        await pilot.press("enter")
        await until(pilot, lambda: session.asked)
    assert session.asked == [("intelligibility", speech)]


async def test_slash_searches_tasks_and_space_types_instead_of_recording(host, screen, loaded):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("slash", *"sarc", "space")
        assert screen.query_one(Input).value == "sarc "
        assert screen.phase is Phase.IDLE
        await pilot.press("enter", "space")
        assert screen.phase is Phase.RECORDING
        assert screen.selected == "sarcasm"


async def test_a_broken_microphone_disables_recording_until_another_is_chosen(
    host, screen, microphones, until, tap
):
    microphones.broken.add(None)
    notices = []
    async with host(screen).run_test(message_hook=notices.append) as pilot:
        await until(pilot, lambda: screen.loaded and not screen.hearing)
        shown = [(notice.message, notice.markup) for notice in notified(notices)]
        assert shown == [("no signal", False)]
        assert screen.query_one("#hint").has_class("-alert")
        await pilot.press("space")
        assert screen.phase is Phase.IDLE
        await pilot.press("d", "down", "enter")
        await until(pilot, lambda: screen.hearing)
        await tap(pilot, screen)
        assert screen.phase is Phase.RECORDING


async def test_a_microphone_that_stopped_can_be_chosen_again(host, screen, microphones, until):
    microphones.broken.add(None)
    async with host(screen).run_test() as pilot:
        await until(pilot, lambda: screen.loaded and not screen.hearing)
        microphones.broken.clear()
        await pilot.press("d", "enter")
        await until(pilot, lambda: screen.hearing)


async def test_a_microphone_failing_while_recording_drops_the_take(
    host, screen, microphones, session, until, loaded
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("space")
        microphones.current.fail = "unplugged"
        screen.post_message(MicrophoneFailed(PlaygroundError("unplugged")))
        await until(pilot, lambda: not screen.hearing)
        assert screen.phase is Phase.IDLE
        assert not microphones.current.recording
    assert session.asked == []


async def test_holding_space_talks_until_it_is_released(
    host, screen, session, until, loaded, hold, speech
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await hold(pilot, screen, 1.0)
        assert (screen.phase, screen.talk_state) == (Phase.RECORDING, TalkState.HOLDING)
        await until(pilot, lambda: session.asked)
    assert session.asked == [("emotion", speech)]


async def test_a_press_that_arrives_late_still_counts_as_a_tap(host, screen, until, loaded):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        key = events.Key("space", " ")
        key.time = time.monotonic() - 10
        pilot.app.post_message(key)
        await until(pilot, lambda: screen.talk_state is TalkState.LOCKED)
        assert screen.phase is Phase.RECORDING


async def test_escape_drops_the_recording_and_the_tasks_get_the_focus_back(
    host, screen, session, until, loaded, tap
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await tap(pilot, screen)
        await pilot.press("escape")
        assert (screen.phase, screen.talk_state) == (Phase.IDLE, TalkState.IDLE)
        await until(pilot, lambda: isinstance(screen.focused, TaskList))
    assert session.asked == []


async def test_a_take_too_short_or_quiet_is_not_sent(
    host, screen, session, microphones, loaded, tap
):
    notices = []
    async with host(screen).run_test(message_hook=notices.append) as pilot:
        await loaded(pilot)
        microphones.current.take = b""
        await tap(pilot, screen)
        await pilot.press("space")
        assert screen.phase is Phase.IDLE
    assert [notice.message for notice in notified(notices)] == [
        "The recording was too short or too quiet, so it was not sent."
    ]
    assert session.asked == []


async def test_the_footer_talk_starts_and_sends_where_releases_are_reported_too(
    host, screen, session, until, loaded, speech
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        screen.release("space", time.monotonic())
        screen.action_talk()
        assert (screen.talk_state, screen.phase) == (TalkState.LOCKED, Phase.RECORDING)
        screen.action_talk()
        await until(pilot, lambda: session.asked)
    assert session.asked == [("emotion", speech)]


async def test_a_recording_made_while_loading_is_answered_once_loaded(
    host, screen, session, until, tap, speech
):
    session.started.clear()
    async with host(screen).run_test() as pilot:
        hint = screen.query_one("#hint", Static)
        await tap(pilot, screen)
        await pilot.press("space")
        assert (screen.phase, screen.pending) == (Phase.IDLE, Recording("emotion", speech))
        assert str(hint.content) == "Kept until the model is ready · esc drops it"
        assert hint.has_class("-warning")
        session.started.set()
        await until(pilot, lambda: session.asked)
        assert screen.pending is None
    assert session.asked == [("emotion", speech)]


async def test_an_answer_to_another_task_is_logged_but_not_shown(
    host, screen, session, until, tap, turns
):
    session.started.clear()
    async with host(screen).run_test() as pilot:
        await tap(pilot, screen)
        await pilot.press("space", "down")
        session.started.set()
        await until(pilot, lambda: turns(screen.query_one(TurnHistory)))
        assert turns(screen.query_one(TurnHistory))[0] == ["emotion", "neutral"]
        assert screen.query_one(AnswerPanel).turn is None


async def test_switching_tasks_drops_the_answer_but_keeps_the_history(
    host, screen, until, loaded, tap, turns
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await tap(pilot, screen)
        await pilot.press("space")
        panel = screen.query_one(AnswerPanel)
        await until(pilot, lambda: panel.turn is not None)
        await pilot.press("down")
        assert (panel.turn, screen.selected) == (None, "sarcasm")
        assert len(turns(screen.query_one(TurnHistory))) == 1


async def test_escape_drops_a_recording_waiting_for_the_model(host, screen, session, loaded, tap):
    session.started.clear()
    async with host(screen).run_test() as pilot:
        await tap(pilot, screen)
        await pilot.press("space")
        assert screen.pending is not None
        await pilot.press("escape")
        assert screen.pending is None
        session.started.set()
        await loaded(pilot)
    assert session.asked == []


async def test_the_loading_time_is_counted_on_the_frame_and_examples_wait_for_the_model(
    host, screen, session, until, loaded, plain
):
    session.started.clear()
    async with host(screen).run_test() as pilot:
        await pilot.press("enter", "down", "enter")
        pane, panel = screen.query_one(TryPane), screen.query_one(AnswerPanel)
        await until(pilot, lambda: pane.border_subtitle[3:] == "Starting the model 1s ")
        assert (panel.progress, plain(panel.render()).strip()) == (
            None,
            "Answers once the model has started",
        )
        hint = screen.query_one("#hint", Static)
        assert str(hint.content) == "Hold space to talk · tap to start"
        session.started.set()
        await loaded(pilot)
        assert (pane.border_subtitle, plain(panel.render()).strip()) == ("", "No answer yet")
    assert session.asked == []


async def test_the_meter_moves_only_while_recording(host, screen, until, loaded, settle, tap):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        meter = screen.query_one(LevelMeter)
        await settle(pilot)
        assert meter.reading.level == 0.0
        await tap(pilot, screen)
        await until(pilot, lambda: meter.reading.level == 0.8)
        await pilot.press("space")
        await settle(pilot)
        assert meter.reading == Reading()


async def test_d_picks_a_microphone_named_on_your_voice_and_escape_keeps_the_old_one(
    host, screen, microphones, until, loaded, plain
):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        first = microphones.current
        await pilot.press("d")
        assert pilot.app.screen.query_one(OptionList).highlighted == 0
        await pilot.press("escape", "d", "down", "enter")
        await until(pilot, lambda: microphones.devices == [None, "Built-in"])
        assert first.closed.is_set()
        assert plain(screen.query_one(VoiceRow).render()).rstrip().endswith("Built-in · d")
        assert isinstance(screen.focused, TaskList)


async def test_escape_clears_a_search_before_going_back(host, screen, loaded):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("slash", *"sarc", "escape")
        assert (screen.query_one(Input).value, isinstance(screen.focused, TaskList)) == ("", True)


async def test_the_footer_hides_what_never_applies_and_greys_what_waits(
    host, screen, session, loaded
):
    session.started.clear()
    async with host(screen).run_test() as pilot:
        assert (screen.check_action("cancel", ()), screen.check_action("listen", ())) == (
            False,
            False,
        )
        screen.example = 0
        assert screen.check_action("run", ()) is None
        session.started.set()
        await loaded(pilot)
        assert screen.check_action("run", ()) is True


async def test_question_mark_toggles_every_key(host, screen):
    async with host(screen).run_test() as pilot:
        await pilot.press("question_mark")
        assert screen.query(HelpPanel)
        await pilot.press("question_mark")
        assert not screen.query(HelpPanel)


async def write(pilot, question, options):
    await pilot.press("n")
    form = pilot.app.screen
    assert isinstance(form, QuestionForm)
    form.query_one("#noul" if not options else "#choice").value = True
    await pilot.pause()
    form.query_one("#question").focus()
    await pilot.press(*question)
    form.query_one("#lines").value = ", ".join(options)
    await pilot.press("enter")
    await pilot.pause()


async def test_a_question_you_write_is_saved_selected_and_asked(
    host, screen, session, store, until, loaded, tap, speech, turns
):
    async with host(screen).run_test(size=(120, 40)) as pilot:
        await loaded(pilot)
        await write(pilot, "How do I sound?", ["calm", "excited"])
        assert screen.selected == "mine-1"
        assert screen.query_one(TaskList).highlighted_option.id == "mine-1"
        assert store.load() == {
            "mine-1": questions.build(
                questions.Draft(Kind.CHOICE, "How do I sound?", ("calm", "excited"))
            )
        }
        await tap(pilot, screen)
        await pilot.press("space")
        await until(pilot, lambda: turns(screen.query_one(TurnHistory)))
        assert turns(screen.query_one(TurnHistory))[0][0] == "How do I sound?"
    assert session.asked == [("How do I sound?", speech)]


async def test_your_question_can_be_changed_and_deleted(host, main_screen, store, loaded):
    screen = main_screen("mine-1", LAUGHTER)
    async with host(screen).run_test(size=(120, 40)) as pilot:
        await loaded(pilot)
        await pilot.press("e")
        form = pilot.app.screen
        form.query_one("#question").value = "Is it a sigh?"
        await pilot.press("enter")
        await pilot.pause()
        assert screen.offered["mine-1"].title == "Is it a sigh?"
        assert "Is it a sigh?" in str(screen.query_one(QuestionPanel).content.renderables[1])
        await pilot.press("e")
        await pilot.press("ctrl+d", "enter")
        await pilot.pause()
        assert ("mine-1" in screen.offered, screen.selected) == (False, "emotion")
    assert store.load() == {}


async def test_only_your_own_questions_offer_edit_and_none_have_examples(host, main_screen, loaded):
    screen = main_screen("mine-1", LAUGHTER)
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        assert screen.check_action("edit_question", ()) is True
        assert screen.query_one(ExampleList).option_count == 0
        screen.selected = "emotion"
        assert screen.check_action("edit_question", ()) is False


async def test_cancelling_the_form_changes_nothing(host, screen, store, loaded):
    async with host(screen).run_test() as pilot:
        await loaded(pilot)
        await pilot.press("n", "escape")
        assert (screen.selected, store.path.exists()) == ("emotion", False)


async def test_a_question_that_cannot_be_saved_still_works_and_says_why(
    host, main_screen, store, loaded
):
    store.path.parent.write_text("not a folder")
    screen = main_screen()
    notices = []
    async with host(screen).run_test(size=(120, 40), message_hook=notices.append) as pilot:
        await loaded(pilot)
        await write(pilot, "Is it loud?", [])
        await pilot.pause()
    (notice,) = notified(notices)
    assert notice.message.startswith(f"Could not save {store.path}")
    assert not notice.markup


async def test_deleting_the_question_a_recording_waits_for_drops_it(
    host, main_screen, session, tap
):
    session.started.clear()
    screen = main_screen("mine-1", LAUGHTER)
    async with host(screen).run_test(size=(120, 40)) as pilot:
        await tap(pilot, screen)
        await pilot.press("space")
        assert screen.pending is not None
        await pilot.press("e")
        await pilot.press("ctrl+d", "enter")
        await pilot.pause()
        assert screen.pending is None
        session.started.set()


async def test_an_answer_to_a_question_deleted_meanwhile_is_still_listed(
    host, main_screen, session, tap, until
):
    session.started.clear()
    deleted = threading.Event()
    answer = session.answer
    session.answer = lambda request, pcm: deleted.wait(5) and answer(request, pcm)
    screen = main_screen("mine-1", LAUGHTER)
    async with host(screen).run_test(size=(120, 40)) as pilot:
        await tap(pilot, screen)
        await pilot.press("space")
        await pilot.press("e")
        session.started.set()
        await until(pilot, lambda: screen.phase is Phase.ANSWERING)
        await pilot.press("ctrl+d", "enter")
        await until(pilot, lambda: "mine-1" not in screen.offered)
        deleted.set()
        await until(pilot, lambda: screen.turns)


async def test_a_clip_that_cannot_play_says_why(host, screen, speaker, loaded, until):
    def broken(path):
        raise PlaygroundError(f"Could not play {path.name}")

    speaker.play = broken
    notices = []
    async with host(screen).run_test(message_hook=notices.append) as pilot:
        await loaded(pilot)
        await pilot.press("enter", "down", "p")
        await until(pilot, lambda: notified(notices))
    shown = [(notice.message, notice.markup) for notice in notified(notices)]
    assert shown == [("Could not play 1.wav", False)]


async def test_clicking_an_example_runs_it(host, screen, session, until, loaded):
    async with host(screen).run_test(size=(120, 40)) as pilot:
        await loaded(pilot)
        await pilot.press("enter", "down")
        await pilot.click(ExampleList, offset=(2, 2))
        await until(pilot, lambda: session.asked)
    assert session.asked == [("emotion-3", "audios/3.wav")]


async def test_clicking_your_voice_starts_a_recording(host, screen, until, loaded):
    async with host(screen).run_test(size=(120, 40)) as pilot:
        await loaded(pilot)
        await pilot.click(VoiceRow)
        await until(pilot, lambda: screen.talk_state is TalkState.LOCKED)
        assert (screen.phase, isinstance(screen.focused, VoiceRow)) == (Phase.RECORDING, True)
