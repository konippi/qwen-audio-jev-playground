"""How long the current take has been recording."""

import time

from textual.reactive import reactive
from textual.widget import Widget

TICK_S = 0.1  # The timer shows tenths of a second


class RecordingTimer(Widget):
    """The elapsed time in the alert colour, keeping its place but hidden unless recording."""

    DEFAULT_CSS = """
    RecordingTimer {
        width: auto;
        height: 1;
        color: $error;
        text-style: bold;
        visibility: hidden;
        &.-recording {
            visibility: visible;
        }
    }
    """

    recording: reactive[bool] = reactive(False, init=False)
    elapsed: reactive[float] = reactive(0.0)

    def __init__(self) -> None:
        super().__init__()
        self._started = 0.0

    def on_mount(self) -> None:
        """Prepare a ticker that runs only while recording."""
        self._ticker = self.set_interval(TICK_S, self._tick, pause=True)

    def watch_recording(self, recording: bool) -> None:
        """Start from zero when recording begins and keep the final time when it ends."""
        self.set_class(recording, "-recording")
        if recording:
            self._started = time.monotonic()
            self.elapsed = 0.0
            self._ticker.resume()
        else:
            self._ticker.pause()
            self._tick()

    def render(self) -> str:
        """Minutes, seconds and tenths."""
        minutes, tenths = divmod(int(self.elapsed * 10), 600)
        return f"{minutes:02d}:{tenths / 10:04.1f}"

    def _tick(self) -> None:
        """Measure the time since recording began."""
        self.elapsed = time.monotonic() - self._started
