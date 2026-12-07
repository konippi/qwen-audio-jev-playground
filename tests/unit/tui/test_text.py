import pytest
from rich.style import Style

from qwen_audio_jev_playground.tui.actions import KEYS, Action, Key, key
from qwen_audio_jev_playground.tui.app import THEME
from qwen_audio_jev_playground.tui.text import (
    KEY_ON_COLOUR_STYLE,
    KEY_STYLE,
    MUTED_STYLE,
    RIGHT_MARK,
    WRONG_MARK,
    drawn,
)

SPACE, ESC, D = Key("space"), Key("esc"), Key("d")


def colour(style):
    return f"ansi_{getattr(Style.parse(style).color, 'name', None)}"


def styled(text):
    return [(text.plain[span.start : span.end], span.style) for span in text.spans]


def test_every_action_has_a_key_named_as_the_footer_names_it():
    assert set(KEYS) == set(Action)
    assert (key(Action.TALK), key(Action.CANCEL)) == (SPACE, ESC)


@pytest.mark.parametrize(
    ("sentence", "plain", "keys"),
    [
        (
            t"Tap {SPACE} to send · {ESC} cancels",
            "Tap space to send · esc cancels",
            ["space", "esc"],
        ),
        (t"{D} changes it", "d changes it", ["d"]),
        (t"Keep holding…", "Keep holding…", []),
    ],
)
def test_each_key_in_a_sentence_is_drawn_as_the_footer_draws_it(sentence, plain, keys):
    text = drawn(sentence)
    assert (text.plain, styled(text)) == (plain, [(label, KEY_STYLE) for label in keys])


def test_the_words_and_the_keys_take_the_styles_asked_for_and_any_other_value_is_a_word():
    text = drawn(t"{'USB'} · {D}", KEY_ON_COLOUR_STYLE, MUTED_STYLE)
    assert (text.plain, text.style, styled(text)) == (
        "USB · d",
        MUTED_STYLE,
        [("d", KEY_ON_COLOUR_STYLE)],
    )


@pytest.mark.parametrize("style", [KEY_STYLE, KEY_ON_COLOUR_STYLE])
def test_a_key_is_never_muted_with_the_words_around_it(style):
    assert Style.parse(style).dim is False


def test_the_colours_of_text_are_those_the_theme_gives_the_same_meaning():
    assert colour(KEY_STYLE) == THEME.variables["footer-key-foreground"]
    assert (colour(RIGHT_MARK.style), colour(WRONG_MARK.style)) == (THEME.success, THEME.error)
