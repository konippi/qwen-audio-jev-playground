"""Try the model on your voice or a task's labelled clips in a full-screen terminal UI."""

from dataclasses import replace
from typing import ClassVar

from textual.app import App
from textual.binding import Binding, BindingType
from textual.theme import BUILTIN_THEMES

from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.tui.key_release import KeyReleased, KeyReleaseDriver
from qwen_audio_jev_playground.tui.screens import MainScreen

BASE_THEME = BUILTIN_THEMES["ansi-dark"]
THEME = replace(
    BASE_THEME,
    name="playground",
    variables={
        **BASE_THEME.variables,
        "border": "ansi_blue",
        "border-blurred": "ansi_bright_black",
        "footer-key-foreground": "ansi_blue",
        "block-cursor-background": "ansi_blue",
        "block-cursor-foreground": "ansi_black",
        "block-cursor-blurred-background": "ansi_default",
        "block-cursor-blurred-foreground": "ansi_blue",
        "block-cursor-blurred-text-style": "bold",
        "scrollbar": "ansi_bright_black",
        "scrollbar-hover": "ansi_white",
        "scrollbar-active": "ansi_white",
        "scrollbar-background": "ansi_default",
        "scrollbar-background-hover": "ansi_default",
        "scrollbar-background-active": "ansi_default",
    },
)


class PlaygroundApp(App[PlaygroundError | None]):
    """The playground in the terminal's colours, which quits with the reason it cannot go on."""

    TITLE = "Qwen-Audio-3.1-Jev-Tiny"
    CSS_PATH = "app.tcss"
    ENABLE_COMMAND_PALETTE = False  # Every action has a key, and the footer needs the room
    BINDINGS: ClassVar[list[BindingType]] = [Binding("q", "quit", "Quit")]

    def __init__(self, main: MainScreen) -> None:
        super().__init__(driver_class=KeyReleaseDriver)
        self.register_theme(THEME)
        self.theme = THEME.name
        self._main = main

    def get_key_display(self, binding: Binding) -> str:
        """Name Enter in words, as the other keys are, since fonts draw its symbol differently."""
        return "enter" if binding.key == "enter" else super().get_key_display(binding)

    def on_mount(self) -> None:
        """Show the main screen."""
        self.push_screen(self._main)

    def on_key_released(self, message: KeyReleased) -> None:
        """Tell the main screen when a key comes up, even under a dialog."""
        self._main.release(message.key, message.time)
