"""How loud the microphone is, as a row of LEDs."""

from enum import StrEnum
from typing import ClassVar

from rich.text import Text
from textual.geometry import Size
from textual.reactive import reactive
from textual.widget import Widget

from qwen_audio_jev_playground.pcm import FLOOR_DB
from qwen_audio_jev_playground.tui.metering import Reading

LIT_LED = "▮"
UNLIT_LED = "▯"  # Hollow, so silence shows whatever the colours
DB_PER_LED = 2  # The level each LIT_LED stands for
LED_COUNT = -FLOOR_DB // DB_PER_LED
QUIET_DB = -40  # At or below this a voice is too quiet
LOUD_DB = -12  # Above this a voice is close to clipping


class Zone(StrEnum):
    """How an LIT_LED is lit, which names its component class."""

    OFF = "off"
    QUIET = "quiet"
    GOOD = "good"
    LOUD = "loud"


def _zone(db: int) -> Zone:
    """How an LIT_LED standing for `db` is lit."""
    if db <= QUIET_DB:
        return Zone.QUIET
    if db > LOUD_DB:
        return Zone.LOUD
    return Zone.GOOD


ZONES = tuple(_zone(FLOOR_DB + led * DB_PER_LED) for led in range(1, LED_COUNT + 1))


class LevelMeter(Widget):
    """LEDs from silence to full scale that rise at once, fall slowly and hold the peak."""

    COMPONENT_CLASSES: ClassVar[set[str]] = {f"level-meter--{zone}" for zone in Zone}
    DEFAULT_CSS = """
    LevelMeter {
        width: auto;
        height: 1;
        & > .level-meter--off {
            color: ansi_bright_black;
        }
        & > .level-meter--quiet {
            text-style: dim;
        }
        & > .level-meter--good {
            color: $success;
        }
        & > .level-meter--loud {
            color: $warning;
        }
    }
    """

    reading: reactive[Reading] = reactive(Reading())

    def reset(self) -> None:
        """Go back to silence."""
        self.reading = Reading()

    def add(self, level: float) -> None:
        """Show a chunk as loud as `level`."""
        self.reading = self.reading.after(level)

    def get_content_width(self, container: Size, viewport: Size) -> int:
        """One cell per LIT_LED."""
        return LED_COUNT

    def render(self) -> Text:
        """Lit LEDs up to the level and at the peak, coloured by how loud each one is."""
        lit = round(self.reading.level * LED_COUNT)
        peak = round(self.reading.peak * LED_COUNT)
        styles = {zone: self.get_component_rich_style(f"level-meter--{zone}") for zone in Zone}
        text = Text()
        for led, zone in enumerate(ZONES, start=1):
            if led <= lit or led == peak:
                text.append(LIT_LED, styles[zone])
            else:
                text.append(UNLIT_LED, styles[Zone.OFF])
        return text
