"""The keys that work on an input, which is your voice or an example clip."""

from textual.binding import Binding, BindingType

from qwen_audio_jev_playground.tui.actions import KEYS, Action

INPUT_BINDINGS: tuple[BindingType, ...] = (
    Binding(KEYS[Action.RUN], f"screen.{Action.RUN}", "Run"),
    Binding(KEYS[Action.LISTEN], f"screen.{Action.LISTEN}", "Listen"),
    Binding(KEYS[Action.HOME], f"screen.{Action.HOME}", "Back"),
)
