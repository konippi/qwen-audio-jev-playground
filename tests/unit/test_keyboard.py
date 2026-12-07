import pytest

from qwen_audio_jev_playground import keyboard
from qwen_audio_jev_playground.keyboard import KeyRepeat


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ({"InitialKeyRepeat": "15\n", "KeyRepeat": "2\n"}, KeyRepeat(0.225, 0.03)),
        ({}, KeyRepeat()),
        (keyboard.subprocess.TimeoutExpired("defaults", 5), KeyRepeat()),
        (FileNotFoundError("defaults"), KeyRepeat()),
    ],
    ids=["set", "unset", "stuck", "not-macos"],
)
def test_key_repeat_is_read_from_macos_settings(monkeypatch, settings, expected):
    def defaults(argv, *, capture_output, text, timeout, check):
        assert (argv[:3], capture_output, text, check) == (
            ["defaults", "read", "-g"],
            True,
            True,
            False,
        )
        if isinstance(settings, Exception):
            raise settings
        return keyboard.subprocess.CompletedProcess(argv, 0, settings.get(argv[3], ""))

    monkeypatch.setattr(keyboard.subprocess, "run", defaults)
    repeat = keyboard.read_key_repeat()
    assert (repeat.delay, repeat.interval) == pytest.approx((expected.delay, expected.interval))
