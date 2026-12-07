"""Logging to stderr for this package."""

import logging
import sys
from enum import StrEnum

PACKAGE = __name__.partition(".")[0]
HANDLER_NAME = f"{PACKAGE}.stderr"
LEVEL_ENV_VAR = "LOG_LEVEL"  # Carries the level into the container


class Level(StrEnum):
    """How much this package logs."""

    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


def configure(level: Level) -> None:
    """Log this package at `level` to stderr."""
    logger = logging.getLogger(PACKAGE)
    for stale in [handler for handler in logger.handlers if handler.get_name() == HANDLER_NAME]:
        logger.removeHandler(stale)
    handler = logging.StreamHandler(sys.stderr)
    handler.set_name(HANDLER_NAME)
    logger.setLevel(level.upper())
    detailed = level is Level.DEBUG
    handler.setFormatter(
        logging.Formatter("%(levelname)s %(name)s: %(message)s" if detailed else "%(message)s")
    )
    logger.addHandler(handler)


def effective_level() -> Level:
    """The configured level."""
    return Level(logging.getLevelName(logging.getLogger(PACKAGE).getEffectiveLevel()).lower())
