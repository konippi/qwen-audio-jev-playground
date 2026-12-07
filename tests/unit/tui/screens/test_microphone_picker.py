import pytest
from textual.widgets import OptionList

from qwen_audio_jev_playground.tui.screens.microphone_picker import Chosen, MicrophonePicker


@pytest.mark.parametrize(
    ("keys", "chosen"),
    [(("down", "enter"), Chosen("USB")), (("up", "enter"), Chosen(None)), (("escape",), None)],
    ids=["enter", "system", "escape"],
)
async def test_enter_chooses_and_escape_keeps_the_microphone(host, keys, chosen):
    app = host(MicrophonePicker(["Built-in", "USB"], "Built-in"))
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.screen.query_one(OptionList).highlighted == 1
        await pilot.press(*keys)
        await pilot.pause()
    assert app.results == [chosen]


async def test_a_microphone_named_in_brackets_is_listed_as_named(host, plain):
    app = host(MicrophonePicker(["[bold] USB [/]"], None))
    async with app.run_test() as pilot:
        await pilot.pause()
        listed = app.screen.query_one(OptionList)
        assert plain(listed.get_option_at_index(1).prompt).strip() == "[bold] USB [/]"
