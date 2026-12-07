"""The task list under a fuzzy search box."""

from collections.abc import Mapping
from string.templatelib import Template
from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.widgets import Input

from qwen_audio_jev_playground.tui.widgets.task_list import Groups, TaskList


class TaskPicker(Vertical):
    """A search box that narrows the task list as you type."""

    BORDER_TITLE = " Tasks "
    DEFAULT_CLASSES = "frame"
    DEFAULT_CSS = """
    TaskPicker {
        width: 40;
        height: 1fr;
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("down", "browse", "Tasks", show=False),
        Binding("escape", "clear", "Clear search", show=False),
    ]

    def __init__(
        self,
        groups: Groups,
        selected: str,
        hints: Mapping[str, Template] | None = None,
    ) -> None:
        """Offer `groups` with `selected` highlighted, and a hint under a heading with no tasks."""
        super().__init__()
        self._groups = groups
        self._selected = selected
        self._hints = hints

    def compose(self) -> ComposeResult:
        """The search box above the list."""
        yield Input(placeholder="Search tasks (/)", classes="frame")
        yield TaskList(self._groups, self._selected, self._hints)

    def regroup(self, groups: Groups, selected: str) -> None:
        """Offer `groups` instead with `selected` highlighted, dropping the search."""
        with self.prevent(Input.Changed):
            self.query_one(Input).value = ""
        self.query_one(TaskList).regroup(groups, selected)

    def focus_search(self) -> None:
        """Put the cursor in the search box."""
        self.query_one(Input).focus()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """Leave Esc to the screen unless there is a search to clear."""
        search = self.query_one(Input)
        return action != "clear" or search.has_focus or bool(search.value)

    def action_browse(self) -> None:
        """Move from the search box to the list."""
        self.query_one(TaskList).focus()

    def action_clear(self) -> None:
        """Show every task again and go back to the list."""
        self.query_one(Input).value = ""
        self.action_browse()

    @on(Input.Changed)
    def _narrow(self, event: Input.Changed) -> None:
        """Narrow the list to the query."""
        self.query_one(TaskList).filter(event.value)

    @on(Input.Submitted)
    def _browse(self) -> None:
        """Go to the list to confirm a match."""
        self.action_browse()
