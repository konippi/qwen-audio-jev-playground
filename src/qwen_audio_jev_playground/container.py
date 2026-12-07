"""The network-isolated inference container."""

import itertools
import os
import shutil
import subprocess
import uuid
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path, PurePosixPath

from qwen_audio_jev_playground import config, contract, log
from qwen_audio_jev_playground.exceptions import PlaygroundError

IMAGE = f"{config.DIST_NAME}:{version(config.DIST_NAME)}"
NAME_PREFIX = "qwen-audio-jev-"  # Names this app's containers and temporary folders
DEFAULT_MEMORY = "6g"  # The model takes 4.2 GiB and a long recording 1 GiB more
ID_LENGTH = 12  # As long as the short ids Docker prints
DOCKER_TIMEOUT_S = 60  # For a docker subcommand, which answers at once unless the daemon is stuck


@dataclass(frozen=True, slots=True)
class Limits:
    """How much of the machine the container may use, which is every CPU unless told."""

    cpus: int = field(default_factory=lambda: os.cpu_count() or 1)
    memory: str = DEFAULT_MEMORY


def require() -> None:
    """Fail early unless Docker is running and holds the image of this version."""
    if shutil.which("docker") is None:
        raise PlaygroundError("Docker is required. Install it and start it.")
    if _docker("version").returncode:
        raise PlaygroundError("Docker is not running. Start it.")
    if _docker("image", "inspect", IMAGE).returncode:
        raise PlaygroundError(f"The image {IMAGE} was not found. Run `make docker-build`.")


def run_argv(inputs: Path, name: str, limits: Limits) -> list[str]:
    """`docker run` arguments for a container named `name` that can write nothing to the host."""
    weights = config.model_source().directory
    mounts = [
        (weights, contract.WEIGHTS_DIR),
        (config.EXAMPLES_DIR, contract.EXAMPLES_DIR),
        (inputs, contract.INPUTS_DIR),
    ]
    return [
        "docker", "run", "--rm", "--init", "--interactive", "--name", name,
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--network", "none", "--read-only", "--tmpfs", "/tmp:size=2g,nosuid,nodev",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "512",
        "--cpus", str(limits.cpus), "--memory", limits.memory, "--memory-swap", limits.memory,
        "--env", f"OMP_NUM_THREADS={limits.cpus}",
        "--env", f"{log.LEVEL_ENV_VAR}={log.effective_level()}",
        *itertools.chain.from_iterable(("--mount", _bind(src, dst)) for src, dst in mounts),
        IMAGE,
    ]  # fmt: skip


@contextmanager
def disposable(inputs: Path, limits: Limits) -> Generator[list[str]]:
    """`docker run` arguments for a container that is removed on exit even if the CLI is killed."""
    name = f"{NAME_PREFIX}{uuid.uuid4().hex[:ID_LENGTH]}"
    try:
        yield run_argv(inputs, name, limits)
    finally:
        _docker("rm", "--force", name)


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    """Run a docker subcommand quietly, failing when the daemon does not answer."""
    argv = ["docker", *args]
    try:
        return subprocess.run(
            argv, capture_output=True, text=True, check=False, timeout=DOCKER_TIMEOUT_S
        )
    except subprocess.TimeoutExpired as exc:
        raise PlaygroundError("Docker did not answer. Restart it.") from exc


def _bind(src: Path, dst: PurePosixPath) -> str:
    """A `--mount` value that binds `src` read-only to `dst`."""
    return f"type=bind,src={src.resolve()},dst={dst},readonly"
