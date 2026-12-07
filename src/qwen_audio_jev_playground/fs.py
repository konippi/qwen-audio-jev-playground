"""Atomic writes, JSON as this package writes it, hashing and safe paths."""

import hashlib
import json
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def write_text_atomic(path: Path, text: str) -> None:
    """Replace `path` with `text` so readers never see a partial file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete_on_close=False
    ) as stream:
        stream.write(text)
        stream.close()
        Path(stream.name).replace(path)


def to_json_line(value: Any) -> str:
    """`value` as one line of JSON that keeps non-ASCII text readable."""
    return json.dumps(value, ensure_ascii=False) + "\n"


def write_json(path: Path, value: Any) -> None:
    """Replace `path` with `value` as indented JSON that keeps non-ASCII text readable."""
    write_text_atomic(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sha256_file(path: Path) -> str:
    """The hex sha256 of the file at `path`."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def tree_digest(files: Iterable[Path], root: Path) -> str:
    """A sha256 over the content of each of `files` and its path relative to `root`."""
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(f"{sha256_file(path)}  {path.relative_to(root).as_posix()}\n".encode())
    return digest.hexdigest()


def inside(root: Path, path: str) -> Path:
    """The file at `path` under `root`, refusing any path that leaves it."""
    root = root.resolve()
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"{path!r} leaves {root}")
    return resolved
