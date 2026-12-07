import logging

import pytest

from qwen_audio_jev_playground import log


@pytest.fixture(autouse=True)
def _restored():
    """Put the package logger back as it was."""
    logger = logging.getLogger(log.PACKAGE)
    handlers, level = logger.handlers[:], logger.level
    yield
    logger.handlers[:] = handlers
    logger.setLevel(level)


def test_configure_replaces_its_handler():
    log.configure(log.Level.DEBUG)
    log.configure(log.Level.WARNING)
    logger = logging.getLogger(log.PACKAGE)
    assert [h.get_name() for h in logger.handlers] == [log.HANDLER_NAME]
    assert log.effective_level() is log.Level.WARNING


@pytest.mark.parametrize(
    ("level", "shown"),
    [
        (log.Level.INFO, "hello"),
        (log.Level.DEBUG, "INFO qwen_audio_jev_playground.x: hello"),
    ],
)
def test_only_debug_logs_name_the_level_and_module(capsys, level, shown):
    log.configure(level)
    logging.getLogger(f"{log.PACKAGE}.x").info("hello")
    assert capsys.readouterr().err == shown + "\n"
