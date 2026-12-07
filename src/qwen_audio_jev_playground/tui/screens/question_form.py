"""Write a question of your own, or change or delete one."""

from dataclasses import dataclass, replace
from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import VerticalScroll
from textual.content import Content
from textual.screen import ModalScreen
from textual.widgets import Footer, Input, RadioButton, RadioSet, Static

from qwen_audio_jev_playground import questions
from qwen_audio_jev_playground.answers import Kind
from qwen_audio_jev_playground.tasks import Request
from qwen_audio_jev_playground.tui.state import KIND_LABELS

FORM_BINDINGS = [
    Binding("tab", "app.focus_next", "next", show=False),
    Binding("shift+tab", "app.focus_previous", "back", show=False),
    Binding("enter", "save", "save", show=False, priority=True),
]


@dataclass(frozen=True, slots=True)
class Saved:
    """The request the form was saved with."""

    request: Request


@dataclass(frozen=True, slots=True)
class Deleted:
    """The question was deleted."""


type Outcome = Saved | Deleted | None


@dataclass(frozen=True, slots=True)
class View:
    """How the form shows an answer kind, with the lines field hidden when it has no title."""

    lines_title: str = ""
    placeholder: str = ""
    note: str = ""


def view(kind: Kind) -> View:
    """How the form shows `kind`."""
    match kind:
        case Kind.CHOICE:
            return View(_span("Options", questions.OPTION_COUNTS), "calm, excited, angry")
        case Kind.NOUL:
            return View(note="Ask something true or false. The answer is how likely it is true.")
        case Kind.SCORE:
            return View(_span("Levels, lowest first", questions.LEVEL_COUNTS), "poor, fair, good")


def _span(name: str, allowed: range) -> str:
    """The title of a field of comma separated `name`, with how many are `allowed`."""
    return f" {name}, comma separated · {allowed.start} to {allowed.stop - 1} "


class KindButton(RadioButton):
    """An answer kind, drawn as a menu's radio item."""

    @property
    def _button(self) -> Content:
        """`(•)` when chosen and `( )` otherwise."""
        return Content("(•)" if self.value else "( )")


class Kinds(RadioSet):
    """The answer kinds, where moving the cursor chooses."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("left,up", "step(-1)", show=False),
        Binding("right,down", "step(1)", show=False),
    ]

    def on_focus(self) -> None:
        """Put the cursor on the chosen kind."""
        self._selected = self.pressed_index

    def action_step(self, by: int) -> None:
        """Choose the kind `by` places along."""
        if by < 0:
            self.action_previous_button()
        else:
            self.action_next_button()
        self.action_toggle_button()


class DeleteCheck(ModalScreen[bool]):
    """Ask once before a question is deleted for good."""

    DEFAULT_CSS = """
    DeleteCheck > Static {
        width: auto;
        padding: 1 2;
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("enter", "dismiss(True)", "Delete", priority=True),
        Binding("escape", "dismiss(False)", "Cancel"),
    ]

    def compose(self) -> ComposeResult:
        """The question above the keys."""
        yield Static("Delete this question?", classes="dialog -danger")
        yield Footer()


class QuestionForm(ModalScreen[Outcome]):
    """A form over the playground that is saved, deleted, or cancelled with nothing."""

    DEFAULT_CSS = """
    QuestionForm {
        & > VerticalScroll {
            width: 70;
            padding: 1;
            border-subtitle-style: dim;
        }
        Kinds {
            layout: horizontal;
            width: 100%;
        }
        Kinds:blur > KindButton.-selected > .toggle--label {
            background: transparent;
        }
        KindButton {
            margin-right: 3;
            &.-on {
                color: $text;
                text-style: bold;
            }
        }
        #note {
            padding: 0 1;
            text-style: dim;
        }
        #error {
            padding: 0 1;
            color: $error;
            text-style: bold;
        }
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        *FORM_BINDINGS,
        Binding("ctrl+d", "delete", "Delete", priority=True),
        Binding("escape", "dismiss", "Cancel"),
    ]

    def __init__(self, request: Request | None = None) -> None:
        """Start from `request` to change it, or from nothing to write a new question."""
        super().__init__()
        self._editing = request is not None
        self._draft = questions.Draft() if request is None else questions.draft(request)

    def compose(self) -> ComposeResult:
        """The answer kind, the question, and its options or levels, each in a titled box."""
        with VerticalScroll(classes="dialog") as form:
            form.border_title = " Edit question " if self._editing else " New question "
            form.border_subtitle = self._keys()
            with Kinds(classes="frame") as kinds:
                kinds.border_title = " Answer "
                for kind in Kind:
                    yield KindButton(KIND_LABELS[kind], value=kind is self._draft.kind, id=kind)
            question = Input(
                self._draft.question,
                placeholder="How does the speaker sound?",
                id="question",
                classes="frame",
            )
            question.border_title = " Question "
            yield question
            yield Input(", ".join(self._draft.lines), id="lines", classes="frame")
            values = Input(
                self._draft.values,
                placeholder="1 to N, one per level",
                id="values",
                classes="frame",
            )
            values.border_title = " Values, lowest first "
            yield values
            yield Static(id="note")
            yield Static(id="error")
        yield Footer()

    def on_mount(self) -> None:
        """Show the fields of the starting kind and put the cursor on it."""
        self._show(self._draft.kind)
        self.query_one(Kinds).focus()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """Offer to delete only a question being changed."""
        return self._editing if action == "delete" else True

    def action_save(self) -> None:
        """Close with the request, unless the SDK would refuse it, which is shown instead."""
        draft = replace(
            self._draft,
            question=self.query_one("#question", Input).value,
            lines=tuple(self.query_one("#lines", Input).value.split(",")),
            values=self.query_one("#values", Input).value,
        )
        try:
            request = questions.build(draft)
        except ValueError as exc:
            self._say("#error", str(exc))
        else:
            self.dismiss(Saved(request))

    @on(RadioSet.Changed)
    def _choose(self, event: RadioSet.Changed) -> None:
        """Show the fields of the chosen kind."""
        self._draft = replace(self._draft, kind=Kind(event.pressed.id))
        self._show(self._draft.kind)

    def action_delete(self) -> None:
        """Delete the question once that is confirmed."""
        self.app.push_screen(DeleteCheck(), self._deleted)

    def _deleted(self, delete: bool | None) -> None:
        """Close and delete the question if confirmed."""
        if delete:
            self.dismiss(Deleted())

    def _keys(self) -> str:
        """The keys that move through the form and save it, as its border names them."""
        keys = (f"{self.app.get_key_display(move)} {move.description}" for move in FORM_BINDINGS)
        return f" {' · '.join(keys)} "

    def _show(self, kind: Kind) -> None:
        """Show the fields `kind` needs and what it expects."""
        fields = view(kind)
        lines = self.query_one("#lines", Input)
        lines.display = bool(fields.lines_title)
        lines.border_title = fields.lines_title
        lines.placeholder = fields.placeholder
        self.query_one("#values").display = kind is Kind.SCORE
        self._say("#note", fields.note)
        self._say("#error", "")

    def _say(self, name: str, text: str) -> None:
        """Show `text` in the line called `name`, taking no room without it."""
        line = self.query_one(name, Static)
        line.update(text)
        line.display = bool(text)
