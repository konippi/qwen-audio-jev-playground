"""Report key releases from terminals that speak the kitty keyboard protocol."""

import os
import re
import selectors
from codecs import getincrementaldecoder
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from textual import constants, events
from textual._loop import loop_last
from textual._parser import ParseError
from textual._xterm_parser import XTermParser
from textual.drivers.linux_driver import (
    KITTY_DISAMBIGUATE_ESCAPE_CODES,
    KITTY_REPORT_ALL_KEYS,
    KITTY_REPORT_ASSOCIATED_TEXT,
    KITTY_REPORT_EVENT_TYPES,
    LinuxDriver,
)
from textual.keys import Keys
from textual.message import Message

# Event types and key sequences are those of https://sw.kovidgoyal.net/kitty/keyboard-protocol/
RELEASE_EVENT = "3"
KEY_WITH_EVENT_RE = re.compile(
    r"\x1b\[(?P<code>[\d:]*);(?P<modifiers>\d*):(?P<event>\d)"
    r"(?P<text>;[\d:]*)?(?P<end>[u~ABCDEFHPQRS])"
)


@dataclass
class KeyReleased(Message):
    """A key came up, under the name its press goes by."""

    key: str


class KeyEventParser(XTermParser):
    """Parse terminal input, reading the event type that the kitty protocol adds to a key."""

    def __init__(self, on_release: Callable[[str], None], debug: bool = False) -> None:
        """Tell `on_release` the name of each key that comes up."""
        super().__init__(debug)
        self._on_release = on_release

    def _sequence_to_key_events(self, sequence: str, alt: bool = False) -> Iterable[events.Key]:
        """Pass presses and repeats on without their event type, and report releases instead."""
        if (typed := KEY_WITH_EVENT_RE.fullmatch(sequence)) is None:
            yield from super()._sequence_to_key_events(sequence, alt)
            return
        parts = typed.groupdict(default="")
        untyped = "\x1b[{code};{modifiers}{text}{end}".format_map(parts)
        if parts["event"] != RELEASE_EVENT:
            yield from super()._sequence_to_key_events(untyped, alt)
            return
        for key in super()._sequence_to_key_events(untyped, alt):
            self._on_release(key.key)
        yield events.Key(Keys.Ignore, sequence)


class KeyReleaseDriver(LinuxDriver):
    """Drive the terminal, asking it to report key releases as well."""

    def start_application_mode(self) -> None:
        """Ask the terminal to report event types, which one without the protocol ignores."""
        super().start_application_mode()
        if not constants.DISABLE_KITTY_KEY:
            flags = (
                KITTY_DISAMBIGUATE_ESCAPE_CODES
                | KITTY_REPORT_EVENT_TYPES
                | KITTY_REPORT_ALL_KEYS
                | KITTY_REPORT_ASSOCIATED_TEXT
            )
            self.write(f"\x1b[={flags}u")
            self.flush()

    def run_input_thread(self) -> None:
        """Read what the terminal sends until the app exits, passing each event on to the app."""
        selector = selectors.SelectSelector()
        selector.register(self.fileno, selectors.EVENT_READ)

        fileno = self.fileno
        EVENT_READ = selectors.EVENT_READ  # noqa: N806

        parser = KeyEventParser(lambda key: self.process_message(KeyReleased(key)), self._debug)
        feed = parser.feed
        tick = parser.tick

        utf8_decoder = getincrementaldecoder("utf-8")().decode
        decode = utf8_decoder
        read = os.read

        def process_selector_events(
            selector_events: list[tuple[selectors.SelectorKey, int]],
            final: bool = False,
        ) -> None:
            for last, (_selector_key, mask) in loop_last(selector_events):
                if mask & EVENT_READ:
                    unicode_data = decode(read(fileno, 1024 * 4), final=final and last)
                    if not unicode_data:
                        break
                    for event in feed(unicode_data):
                        self.process_message(event)
            for event in tick():
                self.process_message(event)

        try:
            while not self.exit_event.is_set():
                process_selector_events(selector.select(0.1))
            selector.unregister(self.fileno)
            process_selector_events(selector.select(0.1), final=True)

        finally:
            selector.close()
            try:
                for event in feed(""):  # noqa: B007
                    pass
            except EOFError, ParseError:
                pass
