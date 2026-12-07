"""The styles of text, and how a sentence with keys in it is drawn."""

from dataclasses import dataclass
from string.templatelib import Interpolation, Template

from rich.text import Text

from qwen_audio_jev_playground.tui.actions import Key

MUTED_STYLE = "dim"
HEADING_STYLE = "bold"
QUESTION_STYLE = "italic"
CONCLUSION_STYLE = "bold"
MATCH_STYLE = "bold underline"  # The letters of a title that a search matched
KEY_STYLE = "bold blue not dim"  # A key stands out of muted words, as the footer draws it
KEY_ON_COLOUR_STYLE = "bold not dim"  # On a colour it stands out only in bold


@dataclass(frozen=True, slots=True)
class Mark:
    """The symbol of a judgement and the style it is drawn in."""

    symbol: str
    style: str


RIGHT_MARK = Mark("✓", "green")
WRONG_MARK = Mark("✗", "red")


def drawn(sentence: Template, key_style: str = KEY_STYLE, style: str = "") -> Text:
    """`sentence` in `style`, with each key in `key_style`."""
    return Text.assemble(*(_part(part, key_style) for part in sentence), style=style)


def mark_of(correct: bool) -> Mark:
    """The mark of a judgement that is `correct` or not."""
    return RIGHT_MARK if correct else WRONG_MARK


def _part(part: str | Interpolation, key_style: str) -> str | tuple[str, str]:
    """`part` of a sentence as text, in `key_style` when it is a key."""
    value = part.value if isinstance(part, Interpolation) else part
    return (value.label, key_style) if isinstance(value, Key) else str(value)
