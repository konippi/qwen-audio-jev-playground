from dataclasses import replace

import pytest
from textual.widgets import Static

from qwen_audio_jev_playground.answers import Judgement
from qwen_audio_jev_playground.tui.hints import Hint
from qwen_audio_jev_playground.tui.text import KEY_ON_COLOUR_STYLE, KEY_STYLE
from qwen_audio_jev_playground.tui.turns import Judged
from qwen_audio_jev_playground.tui.widgets import InputList, RecordingTimer, VoiceRow
from qwen_audio_jev_playground.tui.widgets.example_list import ExampleList


def row(inputs, index, plain):
    return plain(inputs.query_one(ExampleList).get_option_at_index(index).prompt).strip()


def voice(inputs, plain):
    return " ".join(plain(inputs.query_one(VoiceRow).render()).split())


def key_styles(text):
    return [
        str(span.style) for span in text.spans if span.style in {KEY_STYLE, KEY_ON_COLOUR_STYLE}
    ]


def device_key(inputs):
    return key_styles(next(iter(inputs.query_one(VoiceRow).render().columns[1].cells)))


async def test_recording_your_voice_has_its_gauges_and_hint_above_the_examples(host, tasks, plain):
    inputs = InputList()
    async with host(inputs).run_test():
        inputs.show(tasks["emotion"].examples, {})
        assert voice(inputs, plain) == "⏺ Record your voice System default · d"
        assert str(inputs.query_one("#hint", Static).content) == "Hold space to talk · tap to start"
        assert inputs.query_one(ExampleList).highlighted is None
        assert row(inputs, 0, plain).split()[:3] == ["Example", "1", "3.0s"]
        assert "CREMA-D" not in row(inputs, 0, plain)
        assert str(inputs.query_one("#heading", Static).content) == "Examples · CREMA-D"
        inputs.show([replace(tasks["emotion"].examples[0], source="[/] clips")], {})
        assert str(inputs.query_one("#heading", Static).content) == "Examples · [/] clips"


async def test_your_voice_says_it_is_recording_and_the_hint_takes_the_tone(host, tasks, plain):
    inputs = InputList()
    async with host(inputs).run_test() as pilot:
        inputs.show(tasks["emotion"].examples, {})
        timer, hint = inputs.query_one(RecordingTimer), inputs.query_one("#hint")
        assert timer.styles.visibility == "hidden"
        inputs.recording = True
        inputs.hint = Hint.HOLDING
        await pilot.pause()
        assert timer.styles.visibility == "visible"
        assert voice(inputs, plain) == "⏺ Recording System default · d"
        assert inputs.query_one(VoiceRow).has_class("-recording")
        assert hint.has_class("-live")
        inputs.recording = False
        inputs.hint = Hint.DEAF
        inputs.device = "USB"
        assert voice(inputs, plain) == "⏺ Record your voice USB · d"
        assert (hint.has_class("-live"), hint.has_class("-alert")) == (False, True)


@pytest.mark.parametrize(
    ("hint", "style"),
    [
        (Hint.START, KEY_STYLE),
        (Hint.HOLDING, KEY_STYLE),
        (Hint.KEPT, KEY_ON_COLOUR_STYLE),
        (Hint.DEAF, KEY_ON_COLOUR_STYLE),
    ],
)
async def test_a_hint_draws_its_keys_in_blue_unless_its_tone_colours_it(host, hint, style):
    inputs = InputList()
    async with host(inputs).run_test():
        inputs.hint = hint
        assert key_styles(inputs.query_one("#hint", Static).content) == [style]


async def test_the_microphone_key_is_blue_only_off_the_cursor_and_the_recording(host):
    inputs = InputList()
    async with host(inputs).run_test() as pilot:
        inputs.show((), {})
        inputs.screen.set_focus(None)
        await pilot.pause()
        assert device_key(inputs) == [KEY_STYLE]
        inputs.query_one(VoiceRow).focus()
        await pilot.pause()
        assert device_key(inputs) == [KEY_ON_COLOUR_STYLE]
        inputs.screen.set_focus(None)
        await pilot.pause()
        inputs.recording = True
        assert device_key(inputs) == [KEY_ON_COLOUR_STYLE]
        inputs.recording = False
        assert device_key(inputs) == [KEY_STYLE]


async def test_without_examples_only_your_voice_is_offered(host):
    inputs = InputList()
    async with host(inputs).run_test() as pilot:
        inputs.show((), {})
        inputs.query_one(VoiceRow).focus()
        await pilot.press("down")
        assert not inputs.query_one(ExampleList).display
        assert not inputs.query_one("#heading").display
        assert isinstance(inputs.screen.focused, VoiceRow)


@pytest.mark.parametrize(
    ("judgement", "note"),
    [
        (Judgement("neutral", True), "✓ neutral"),
        (Judgement("happy", False), "✗ said neutral"),
        (Judgement("3.42", None), "said neutral, label 3.42"),
    ],
    ids=["right", "wrong", "unjudged"],
)
async def test_a_run_example_shows_what_was_said_and_if_it_was_right(
    host, tasks, plain, judgement, note
):
    inputs = InputList()
    async with host(inputs).run_test():
        inputs.show(tasks["emotion"].examples, {})
        inputs.query_one(ExampleList).show_outcomes({0: Judged("neutral", judgement)})
        assert row(inputs, 0, plain).endswith(note)
        inputs.show(tasks["emotion"].examples, {})
        assert not row(inputs, 0, plain).endswith(note)


def reported(messages, kind):
    """The input of each message of `kind`, once however far it bubbled."""
    return list({id(m): m.example for m in messages if isinstance(m, kind)}.values())


async def test_the_cursor_moves_between_your_voice_and_the_examples(host, tasks):
    inputs = InputList()
    messages = []
    async with host(inputs).run_test(message_hook=messages.append) as pilot:
        inputs.show(tasks["emotion"].examples, {})
        inputs.query_one(VoiceRow).focus()
        await pilot.press("down", "down")
        await pilot.pause()
        assert not inputs.query_one(VoiceRow).has_class("-current")
        await pilot.press("up", "up")
        await pilot.pause()
        assert isinstance(inputs.screen.focused, VoiceRow)
        assert inputs.query_one(ExampleList).highlighted is None
    assert reported(messages, InputList.Pointed) == [None, 0, 1, 0, None]


async def test_a_click_reports_the_input_under_it(host, tasks):
    inputs = InputList()
    messages = []
    async with host(inputs).run_test(message_hook=messages.append) as pilot:
        inputs.show(tasks["emotion"].examples, {})
        await pilot.click(ExampleList, offset=(2, 2))
        await pilot.click(VoiceRow)
        await pilot.pause()
    assert reported(messages, InputList.Clicked) == [2, None]
