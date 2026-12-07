import pytest

from qwen_audio_jev_playground.tui.actions import Key
from qwen_audio_jev_playground.tui.text import KEY_STYLE
from qwen_audio_jev_playground.tui.widgets import TaskList
from qwen_audio_jev_playground.tui.widgets.task_list import POINTER

GROUPS = {
    "Choice": {"emotion": "Emotion recognition", "scene": "Acoustic scene"},
    "Yes or no": {"sarcasm": "Sarcasm detection"},
}


def options(tasks):
    return [tasks.get_option_at_index(i) for i in range(tasks.option_count)]


def listed(tasks):
    return [option.id for option in options(tasks) if option.id is not None]


def pointed(tasks):
    return [o.id for o in options(tasks) if o.id and list(o.prompt.columns[0].cells) == [POINTER]]


def highlighted(tasks):
    option = tasks.highlighted_option
    assert option is not None
    return option.id


async def test_the_selected_task_starts_highlighted_with_the_pointer(host):
    tasks = TaskList(GROUPS, "sarcasm")
    async with host(tasks).run_test() as pilot:
        await pilot.pause()
        assert (highlighted(tasks), pointed(tasks)) == ("sarcasm", ["sarcasm"])


async def test_the_tasks_sit_under_headings_that_cannot_be_chosen(host):
    tasks = TaskList(GROUPS, "emotion")
    async with host(tasks).run_test():
        headings = [o for o in options(tasks) if o.id is None]
        assert [(str(o.prompt).strip(), o.disabled) for o in headings] == [
            ("CHOICE", True),
            ("YES OR NO", True),
        ]


async def test_moving_the_highlight_moves_the_pointer_past_headings_and_reports_the_task(host):
    messages = []
    tasks = TaskList(GROUPS, "scene")
    async with host(tasks).run_test(message_hook=messages.append) as pilot:
        await pilot.press("down")
        await pilot.pause()
        assert pointed(tasks) == ["sarcasm"]
    assert [m.task for m in messages if isinstance(m, TaskList.Changed)][-1] == "sarcasm"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("sarc", ["sarcasm"]),
        ("acou", ["scene"]),
        ("sc", ["scene", "sarcasm"]),
        ("ion", ["emotion", "sarcasm"]),
        ("xyz", []),
        ("", ["emotion", "scene", "sarcasm"]),
    ],
    ids=[
        "name-prefix",
        "description-prefix",
        "prefix-before-fuzzy",
        "name-before-description",
        "no-match",
        "empty-query",
    ],
)
async def test_filtering_keeps_matches_best_first(host, query, expected):
    tasks = TaskList(GROUPS, "emotion")
    async with host(tasks).run_test():
        tasks.filter(query)
        assert listed(tasks) == expected


@pytest.mark.parametrize(("query", "expected"), [("o", "sarcasm"), ("scene", "scene")])
async def test_filtering_keeps_the_selection_while_it_is_listed(host, query, expected):
    tasks = TaskList(GROUPS, "sarcasm")
    async with host(tasks).run_test() as pilot:
        tasks.filter(query)
        await pilot.pause()
        assert (highlighted(tasks), pointed(tasks)) == (expected, [expected])


async def test_a_heading_with_no_tasks_shows_its_hint(host):
    tasks = TaskList({"Yours": {}, **GROUPS}, "emotion", {"Yours": t"Press {Key('n')}"})
    async with host(tasks).run_test():
        heading, hint = options(tasks)[:2]
        text = next(iter(hint.prompt.columns[1].cells))
        assert str(heading.prompt) == "YOURS"
        assert (hint.disabled, text.plain) == (True, "Press n")
        assert [(span.start, span.end, span.style) for span in text.spans] == [(6, 7, KEY_STYLE)]


async def test_regroup_lists_the_new_groups_and_highlights_the_selected(host):
    tasks = TaskList(GROUPS, "emotion")
    async with host(tasks).run_test() as pilot:
        tasks.regroup({"Yours": {"mine-1": "Is it?"}, **GROUPS}, "mine-1")
        await pilot.pause()
        assert listed(tasks)[0] == "mine-1"
        assert (highlighted(tasks), pointed(tasks)) == ("mine-1", ["mine-1"])
