"""Where the playground keeps its files, and the pinned sources it downloads."""

import tomllib
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from platformdirs import user_cache_path, user_data_path

DIST_NAME = "qwen-audio-jev-playground"  # The distribution, which also names the image
CACHE_DIR = user_cache_path(DIST_NAME)  # Downloads, which can be fetched again
DATA_DIR = user_data_path(DIST_NAME)  # Your own questions, which stay on this machine
MODELS_DIR = CACHE_DIR / "models"
EXAMPLES_DIR = CACHE_DIR / "examples"


@dataclass(frozen=True, slots=True, kw_only=True)
class ModelSource:
    """Where the pinned weights come from."""

    repo_id: str
    revision: str
    license: str
    allow_patterns: tuple[str, ...]

    @property
    def directory(self) -> Path:
        """The local directory the weights download to."""
        return MODELS_DIR / Path(self.repo_id).name


@dataclass(frozen=True, slots=True, kw_only=True)
class ExampleSource:
    """Where the pinned task catalog and example clips come from."""

    repository: str
    revision: str
    sha256: str


@cache
def model_source() -> ModelSource:
    """Read model.toml once."""
    data = _pinned("model.toml")
    data["allow_patterns"] = tuple(data["allow_patterns"])
    return ModelSource(**data)


@cache
def example_source() -> ExampleSource:
    """Read examples.toml once."""
    return ExampleSource(**_pinned("examples.toml"))


def _pinned(name: str) -> dict[str, Any]:
    """The pinned source in the packaged file `name`."""
    return tomllib.loads(resources.files(__package__).joinpath(name).read_text())
