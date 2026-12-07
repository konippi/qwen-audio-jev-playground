"""The mark a download carries once it was verified."""

from pathlib import Path

from qwen_audio_jev_playground.fs import write_text_atomic

MARKER_FILE = ".verified"  # The file that names the revision a download was verified as


def is_verified(directory: Path, revision: str) -> bool:
    """Whether `directory` was marked as holding a verified `revision`."""
    marker = directory / MARKER_FILE
    return marker.is_file() and marker.read_text().strip() == revision


def mark_verified(directory: Path, revision: str) -> None:
    """Record that `directory` holds a verified `revision`."""
    write_text_atomic(directory / MARKER_FILE, f"{revision}\n")


def unmark_verified(directory: Path) -> None:
    """Forget that `directory` was verified."""
    (directory / MARKER_FILE).unlink(missing_ok=True)
