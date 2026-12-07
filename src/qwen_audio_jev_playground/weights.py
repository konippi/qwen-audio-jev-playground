"""The pinned model weights, verified by sha256."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

lazy from huggingface_hub import snapshot_download
lazy from pydantic import TypeAdapter, ValidationError

from qwen_audio_jev_playground.config import model_source
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.fs import sha256_file
from qwen_audio_jev_playground.verification import (
    MARKER_FILE,
    is_verified,
    mark_verified,
    unmark_verified,
)

MANIFEST_FILE = "HF_EXPORT_COMPLETE.json"
HUB_DIR = ".cache"  # Holds the state of the download, which is not part of the weights

logger = logging.getLogger(__name__)


def ready() -> bool:
    """Whether the pinned weights are downloaded and verified."""
    source = model_source()
    return is_verified(source.directory, source.revision)


def ensure() -> None:
    """Download and verify the weights unless already done."""
    if ready():
        return
    source = model_source()
    unmark_verified(source.directory)
    logger.info("Downloading %s (%s)", source.repo_id, source.license)
    try:
        snapshot_download(
            source.repo_id,
            revision=source.revision,
            allow_patterns=list(source.allow_patterns),
            local_dir=source.directory,
        )
    except OSError as exc:
        reason = str(exc).partition("\n")[0]
        raise PlaygroundError(f"Could not download {source.repo_id}: {reason}") from exc
    verify(source.directory)
    mark_verified(source.directory, source.revision)
    logger.info("Verified the weights in %s", source.directory)


@dataclass(frozen=True, slots=True, kw_only=True)
class ManifestEntry:
    """One exported file with its size and sha256."""

    file: str
    bytes: int
    sha256: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Manifest:
    """The export manifest the SDK writes after a successful export."""

    status: Literal["PASS"]
    format: Literal["huggingface_qwen_audio_jev_v1"]
    files: tuple[ManifestEntry, ...]


def verify(directory: Path) -> None:
    """Check that `directory` holds the data files of its export manifest, intact, and no others."""
    manifest = _manifest(directory / MANIFEST_FILE)
    entries = [entry for entry in manifest.files if not entry.file.endswith(".py")]
    for entry in entries:
        if not _intact(directory, entry):
            raise PlaygroundError(f"The integrity check failed for {entry.file}.")
    expected = {MANIFEST_FILE, MARKER_FILE} | {entry.file for entry in entries}
    for file in directory.rglob("*"):
        name = file.relative_to(directory)
        if file.is_file() and name.parts[0] != HUB_DIR and name.as_posix() not in expected:
            raise PlaygroundError(f"{file} is not in the manifest. Delete it and start again.")


def _intact(directory: Path, entry: ManifestEntry) -> bool:
    """Whether the file of `entry` is a plain file in `directory` with the listed size and hash."""
    file = directory / entry.file
    if file.is_symlink() or not file.is_file():
        return False
    if not file.resolve().is_relative_to(directory.resolve()):
        return False
    return file.stat().st_size == entry.bytes and sha256_file(file) == entry.sha256


def _manifest(path: Path) -> Manifest:
    try:
        return TypeAdapter(Manifest).validate_json(path.read_bytes(), strict=True)
    except OSError as exc:
        raise PlaygroundError(f"{path} is missing or unreadable.") from exc
    except ValidationError as exc:
        error = exc.errors()[0]
        where = ".".join(map(str, error["loc"]))
        raise PlaygroundError(f"{path} is invalid at {where}: {error['msg']}") from exc
