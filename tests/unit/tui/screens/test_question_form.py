import pytest
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.widgets import Input, RadioButton, RadioSet, Static

from qwen_audio_jev_playground import questions
from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.tui.screens.question_form import Deleted, QuestionForm, Saved


async def test_a_new_question_starts_at_the_top_and_is_saved_on_enter(host):
    app = host(QuestionForm())
    async with app.run_test() as pilot:
        assert app.screen.focused is app.child.query_one(RadioSet)
        await pilot.press("tab", *"Is it q?", "tab", *"calm, excited,", "enter")
    saved = questions.build(questions.Draft(Kind.CHOICE, "Is it q?", ("calm", "excited")))
    assert app.results == [Saved(saved)]


CHOICE_LINES = (" Options, comma separated · 2 to 64 ", "calm, excited, angry")
SCORE_LINES = (" Levels, lowest first, comma separated · 2 to 10 ", "poor, fair, good")
YES_OR_NO = "Ask something true or false. The answer is how likely it is true."


async def test_the_kinds_are_offered_by_name_with_the_keys_on_the_border(host):
    app = host(QuestionForm())
    async with app.run_test():
        buttons = list(app.child.query(RadioButton))
        assert [str(button.label) for button in buttons] == ["Choice", "Yes or no", "Score"]
        enter = app.get_key_display(Binding("enter", "save"))
        assert app.child.query_one(VerticalScroll).border_subtitle == (
            f" tab next · shift+tab back · {enter} save "
        )


@pytest.mark.parametrize(
    ("kind", "lines", "values", "note"),
    [
        (Kind.NOUL, ("", ""), False, YES_OR_NO),
        (Kind.SCORE, SCORE_LINES, True, ""),
        (Kind.CHOICE, CHOICE_LINES, False, ""),
    ],
    ids=["yes-or-no", "score", "choice"],
)
async def test_each_kind_shows_only_its_fields(host, kind, lines, values, note):
    app = host(QuestionForm())
    async with app.run_test() as pilot:
        form = app.child
        form.query_one("#score").value = True
        await pilot.pause()
        form.query_one(f"#{kind}").value = True
        await pilot.pause()
        field = form.query_one("#lines", Input)
        assert field.display is bool(lines[0])
        assert (field.border_title, field.placeholder) == lines
        assert form.query_one("#values").display is values
        shown = form.query_one("#note", Static)
        assert (shown.display, str(shown.content)) == (bool(note), note)


async def test_a_refused_question_shows_why_and_stays_open(host):
    app = host(QuestionForm())
    async with app.run_test() as pilot:
        await pilot.press("tab", "Q", "enter")
        assert "2 to 64 options" in str(app.child.query_one("#error", Static).content)
        assert (app.results, app.screen) == ([], app.child)


async def test_escape_returns_nothing_and_a_new_question_cannot_be_deleted(host):
    app = host(QuestionForm())
    async with app.run_test() as pilot:
        assert app.child.check_action("delete", ()) is False
        await pilot.press("escape")
    assert app.results == [None]


def test_the_private_parts_of_textual_that_the_kinds_redefine_are_still_there():
    assert hasattr(RadioSet, "_selected")
    assert hasattr(RadioButton, "_button")


async def test_the_arrow_keys_choose_the_answer_kind(host):
    app = host(QuestionForm())
    async with app.run_test() as pilot:
        await pilot.press("right")
        assert app.child.query_one(RadioSet).pressed_button.id == Kind.NOUL
        assert not app.child.query_one("#lines").display
        await pilot.press("left")
        assert app.child.query_one(RadioSet).pressed_button.id == Kind.CHOICE


async def test_shift_tab_goes_back_and_enter_on_the_answer_kind_submits(host):
    request = questions.build(questions.Draft(Kind.NOUL, "Q"))
    app = host(QuestionForm(request))
    async with app.run_test() as pilot:
        await pilot.press("tab", "shift+tab")
        assert app.screen.focused is app.child.query_one(RadioSet)
        await pilot.press("enter")
    assert app.results == [Saved(request)]


async def test_editing_starts_from_the_question_and_can_delete_it(host):
    request = questions.build(questions.Draft(Kind.SCORE, "How clear?", ("low", "high"), "0 10"))
    app = host(QuestionForm(request))
    async with app.run_test(size=(100, 40)) as pilot:
        form = app.child
        assert form.query_one("#question", Input).value == "How clear?"
        assert form.query_one("#lines", Input).value == "low, high"
        assert form.query_one("#values", Input).value == "0 10"
        assert form.query_one(RadioSet).pressed_button.id == Kind.SCORE
        await pilot.press("left")
        assert form.query_one(RadioSet).pressed_button.id == Kind.NOUL
        await pilot.press("ctrl+d", "escape")
        assert (app.results, app.screen) == ([], form)
        await pilot.press("ctrl+d", "enter")
    assert app.results == [Deleted()]


async def test_the_form_scrolls_in_a_small_terminal(host):
    request = questions.build(questions.Draft(Kind.SCORE, "Q", ("low", "high")))
    app = host(QuestionForm(request))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("enter")
    assert app.results == [Saved(request)]
