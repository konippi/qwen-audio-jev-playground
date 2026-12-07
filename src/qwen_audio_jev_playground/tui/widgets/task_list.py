"""The tasks to choose from."""

from collections.abc import Mapping
from dataclasses import dataclass
from string.templatelib import Template
from typing import ClassVar

from rich.table import Table
from rich.text import Text
from textual import on
from textual.binding import Binding, BindingType
from textual.fuzzy import Matcher
from textual.message import Message
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from qwen_audio_jev_playground.tui.text import HEADING_STYLE, MATCH_STYLE, MUTED_STYLE, drawn

POINTER = ">"

type Groups = Mapping[str, Mapping[str, str]]  # The title of each task by name, under headings


class TaskList(OptionList):
    """Tasks under headings, with a pointer at the highlighted one, that narrow to a fuzzy query."""

    DEFAULT_CSS = """
    TaskList {
        height: 1fr;
        border: none;
        &:focus {
            border: none;
        }
        & > .option-list--option-disabled {
            color: $text;
        }
    }
    """
    BINDINGS: ClassVar[list[BindingType]] = [Binding("enter", "select", "Open")]

    @dataclass
    class Changed(Message):
        """Another task was highlighted."""

        task: str

    class Opened(Message):
        """The highlighted task was opened to try it."""

    def __init__(
        self,
        groups: Groups,
        selected: str,
        hints: Mapping[str, Template] | None = None,
    ) -> None:
        """List `groups` with `selected` highlighted, and a hint under a heading with no tasks."""
        super().__init__()
        self._groups = groups
        self._selected = selected
        self._hints = hints or {}
        self._tasks: dict[str, str] = {}
        self._titles: dict[str, Text] = {}
        self._pointed: str | None = None

    def on_mount(self) -> None:
        """List the tasks."""
        self.regroup(self._groups, self._selected)

    def regroup(self, groups: Groups, selected: str) -> None:
        """List `groups` instead, with `selected` highlighted."""
        self._groups = groups
        self._selected = selected
        self._tasks = {name: title for tasks in groups.values() for name, title in tasks.items()}
        self.filter("")

    def filter(self, query: str) -> None:
        """Show only the tasks matching `query`, best first, keeping the selection if it stays."""
        if query:
            self._list_matches(Matcher(query))
        else:
            self._list_grouped()
        if self._selected in self._titles:
            self.highlighted = self.get_option_index(self._selected)
        elif self._titles:
            self.highlighted = self.get_option_index(next(iter(self._titles)))

    def _list_grouped(self) -> None:
        """List every task under its heading."""
        self._titles = {name: Text(title) for name, title in self._tasks.items()}
        self._relist(self._grouped())

    def _list_matches(self, matcher: Matcher) -> None:
        """List the tasks whose title matches, best first, with the matching letters marked."""
        scores = {name: matcher.match(title) for name, title in self._tasks.items()}
        matching = (name for name, score in scores.items() if score > 0)
        best_first = sorted(matching, key=scores.__getitem__, reverse=True)
        self._titles = {name: _marked(matcher, self._tasks[name]) for name in best_first}
        self._relist([self._option(name) for name in best_first])

    def _relist(self, options: list[Option]) -> None:
        """List `options` instead, none of which is pointed at yet."""
        self._pointed = None
        self.set_options(options)

    def _grouped(self) -> list[Option]:
        """Every task under its heading, with a hint under a heading that has none."""
        options: list[Option] = []
        for heading, tasks in self._groups.items():
            options.append(_heading(heading, first=not options))
            options += [self._option(name) for name in tasks]
            if not tasks and heading in self._hints:
                options.append(_hint(self._hints[heading]))
        return options

    def _option(self, name: str) -> Option:
        """The task `name`, without the pointer."""
        return Option(_entry(self._titles[name], pointed=False), id=name)

    @on(OptionList.OptionHighlighted)
    def _report(self, event: OptionList.OptionHighlighted) -> None:
        """Move the pointer to the highlighted task and report it by name."""
        event.stop()
        name = event.option.id
        if name not in self._titles:
            return
        if self._pointed is not None:
            self.replace_option_prompt(
                self._pointed, _entry(self._titles[self._pointed], pointed=False)
            )
        self.replace_option_prompt(name, _entry(self._titles[name], pointed=True))
        self._pointed = name
        self._selected = name
        self.post_message(self.Changed(name))

    @on(OptionList.OptionSelected)
    def _open(self, event: OptionList.OptionSelected) -> None:
        """Report the task opened."""
        event.stop()
        self.post_message(self.Opened())


def _heading(heading: str, *, first: bool) -> Option:
    """`heading` in capitals, a line below what is above it unless it is the `first`."""
    gap = "" if first else "\n"
    return Option(Text(gap + heading.upper(), style=HEADING_STYLE), disabled=True)


def _hint(hint: Template) -> Option:
    """`hint` in the place of a task, where it cannot be chosen."""
    return Option(_entry(drawn(hint, style=MUTED_STYLE), pointed=False), disabled=True)


def _marked(matcher: Matcher, title: str) -> Text:
    """`title` with the letters that match the query marked."""
    text = Text(title)
    for span in matcher.highlight(title).spans:
        text.stylize(MATCH_STYLE, span.start, span.end)
    return text


def _entry(title: Text, *, pointed: bool) -> Table:
    """`title` after the pointer when `pointed`, wrapped under itself clear of the scrollbar."""
    row = Table.grid(padding=(0, 1, 0, 0), pad_edge=True)
    row.add_column(width=1)
    row.add_column()
    row.add_row(POINTER if pointed else "", title)
    return row
