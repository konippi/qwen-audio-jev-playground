import ast
import inspect
import os
import queue
import textwrap
import threading

import pytest
from textual import constants, events
from textual.drivers.linux_driver import LinuxDriver

from qwen_audio_jev_playground.tui.key_release import KeyEventParser, KeyReleaseDriver


def parse(data):
    """The keys pressed and the keys released in `data`."""
    released = []
    parser = KeyEventParser(released.append)
    pressed = [event.key for event in parser.feed(data) if isinstance(event, events.Key)]
    return pressed, released


@pytest.mark.parametrize(
    ("data", "pressed", "released"),
    [
        ("\x1b[32;;32u", ["space"], []),
        ("\x1b[32;1:1;32u", ["space"], []),
        ("\x1b[32;1:2;32u", ["space"], []),
        ("\x1b[32;1:3u", [], ["space"]),
        ("\x1b[1;1:3A", [], ["up"]),
        ("\x1b[97;5:3u", [], ["ctrl+a"]),
        ("a", ["a"], []),
    ],
    ids=["press", "typed-press", "repeat", "release", "arrow", "modified", "legacy"],
)
def test_releases_are_reported_and_everything_else_is_left_to_textual(data, pressed, released):
    assert parse(data) == (pressed, released)


@pytest.mark.parametrize(
    ("disabled", "written"), [(False, ["\x1b[=27u"]), (True, [])], ids=["enabled", "disabled"]
)
def test_the_driver_asks_for_event_types_unless_kitty_keys_are_off(monkeypatch, disabled, written):
    monkeypatch.setattr(LinuxDriver, "start_application_mode", lambda self: None)
    monkeypatch.setattr(constants, "DISABLE_KITTY_KEY", disabled)
    sent = []
    monkeypatch.setattr(KeyReleaseDriver, "write", lambda self, data: sent.append(data))
    monkeypatch.setattr(KeyReleaseDriver, "flush", lambda self: None)
    object.__new__(KeyReleaseDriver).start_application_mode()
    assert sent == written


def _loop(function):
    """The statements of `function` without docstrings, and the one building its parser."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and ast.get_docstring(node) is not None:
            node.body = node.body[1:]
    (definition,) = tree.body
    assert isinstance(definition, ast.FunctionDef)
    body = definition.body
    parser = next(ast.unparse(node) for node in body if ast.unparse(node).startswith("parser ="))
    return parser, [ast.dump(node) for node in body if not ast.unparse(node).startswith("parser =")]


def test_the_input_loop_is_textuals_with_only_the_parser_swapped():
    ours, theirs = _loop(KeyReleaseDriver.run_input_thread), _loop(LinuxDriver.run_input_thread)
    assert theirs[0] == "parser = XTermParser(self._debug)"
    assert ours[0].startswith("parser = KeyEventParser(")
    assert ours[1] == theirs[1]


def test_the_input_loop_reports_presses_and_releases_read_from_the_terminal(monkeypatch):
    read, write = os.pipe()
    driver = object.__new__(KeyReleaseDriver)
    driver.fileno, driver.exit_event, driver._debug = read, threading.Event(), False
    received = queue.Queue()
    monkeypatch.setattr(KeyReleaseDriver, "process_message", lambda self, m: received.put(m))
    loop = threading.Thread(target=driver.run_input_thread)
    loop.start()
    os.write(write, b"\x1b[32;;32u\x1b[32;1:3u")
    os.close(write)
    messages = [received.get(timeout=5) for _ in range(2)]
    driver.exit_event.set()
    loop.join(5)
    os.close(read)
    assert [(type(m).__name__, m.key) for m in messages] == [
        ("Key", "space"),
        ("KeyReleased", "space"),
    ]
