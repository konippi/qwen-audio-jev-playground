import pytest
from textual.widgets import Input

from qwen_audio_jev_playground.tui.widgets import TaskList, TaskPicker

GROUPS = {
    "Choice": {"emotion": "Emotion recognition"},
    "Yes or no": {"sarcasm": "Sarcasm detection"},
}


@pytest.mark.parametrize("key", ["enter", "down"])
async def test_typing_narrows_the_list_and_a_key_moves_to_it(host, key):
    picker = TaskPicker(GROUPS, "emotion")
    async with host(picker).run_test() as pilot:
        picker.focus_search()
        await pilot.press(*"sarc", key)
        tasks = picker.query_one(TaskList)
        assert (tasks.option_count, tasks.has_focus) == (1, True)


async def test_escape_clears_the_search(host):
    picker = TaskPicker(GROUPS, "emotion")
    async with host(picker).run_test() as pilot:
        picker.focus_search()
        await pilot.press(*"sarc", "escape")
        assert picker.query_one(Input).value == ""
        assert picker.query_one(TaskList).option_count == 4
