"""The SDK's pinned task catalog and example clips, verified by sha256."""

import http.client
import logging
import tarfile
import tempfile
import urllib.request
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from qwen_audio_jev_playground import config
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.fs import tree_digest
from qwen_audio_jev_playground.verification import is_verified, mark_verified

ARCHIVE_URL = "https://github.com/{repository}/archive/{revision}.tar.gz"
SOURCE_DIR = "examples"  # The only folder of the SDK's checkout that is kept
KEPT_SUFFIXES = {".json", ".jsonl", ".md", ".wav"}  # Data only, so no code of the SDK is downloaded
DOWNLOAD_TIMEOUT_S = 60

logger = logging.getLogger(__name__)


def ready() -> bool:
    """Whether the pinned examples are downloaded and verified."""
    return is_verified(config.EXAMPLES_DIR, config.example_source().revision)


def ensure() -> None:
    """Download and verify the examples unless already done."""
    if ready():
        return
    source = config.example_source()
    url = ARCHIVE_URL.format(repository=source.repository, revision=source.revision)
    logger.info("Downloading the examples of %s", source.repository)
    config.EXAMPLES_DIR.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=config.EXAMPLES_DIR.parent, prefix=".examples."
    ) as scratch:
        fresh = Path(scratch) / SOURCE_DIR
        _download(url, fresh)
        if digest(fresh) != source.sha256:
            raise PlaygroundError(f"The integrity check failed for {url}.")
        mark_verified(fresh, source.revision)
        try:
            if config.EXAMPLES_DIR.exists():
                config.EXAMPLES_DIR.replace(Path(scratch) / "stale")
            fresh.replace(config.EXAMPLES_DIR)
        except OSError as exc:
            raise PlaygroundError(f"Could not replace {config.EXAMPLES_DIR}: {exc}") from exc
    logger.info("Verified the examples in %s", config.EXAMPLES_DIR)


def digest(directory: Path) -> str:
    """The sha256 that pins the data files under `directory`."""
    files = (
        path for path in directory.rglob("*") if path.is_file() and path.suffix in KEPT_SUFFIXES
    )
    return tree_digest(files, directory)


def _download(url: str, into: Path) -> None:
    """Extract the data files of the examples folder in the archive at `url` to `into`."""
    try:
        with (
            urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_S) as response,
            tarfile.open(fileobj=response, mode="r|gz") as archive,
        ):
            archive.extractall(into, members=_kept(archive), filter="data")
    except (OSError, http.client.HTTPException, tarfile.TarError) as exc:
        raise PlaygroundError(f"Could not download {url}: {exc}") from exc


def _kept(archive: tarfile.TarFile) -> Iterator[tarfile.TarInfo]:
    """The data files under the examples folder of `archive`, named relative to that folder."""
    for member in archive:
        path = PurePosixPath(member.name)
        in_folder = path.parts[1:2] == (SOURCE_DIR,)
        if in_folder and member.isfile() and path.suffix in KEPT_SUFFIXES:
            yield member.replace(name=PurePosixPath(*path.parts[2:]).as_posix())
