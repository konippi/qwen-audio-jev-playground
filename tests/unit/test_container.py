import os
import subprocess
from importlib.metadata import version

import pytest

from qwen_audio_jev_playground import config, container, log
from qwen_audio_jev_playground.container import IMAGE
from qwen_audio_jev_playground.exceptions import PlaygroundError

DOCKER = container._docker  # The real one, which the unit tests otherwise refuse to run


def test_run_argv_isolates_the_container(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path / "models")
    monkeypatch.setattr(config, "EXAMPLES_DIR", tmp_path / "examples")
    inputs = tmp_path / "inputs"
    argv = container.run_argv(inputs, "box", container.Limits(cpus=3))
    root = tmp_path.resolve()
    assert argv == [
        "docker", "run", "--rm", "--init", "--interactive", "--name", "box",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--network", "none", "--read-only", "--tmpfs", "/tmp:size=2g,nosuid,nodev",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "512",
        "--cpus", "3", "--memory", "6g", "--memory-swap", "6g",
        "--env", "OMP_NUM_THREADS=3", "--env", f"LOG_LEVEL={log.effective_level()}",
        "--mount", f"type=bind,src={root}/models/Qwen-Audio-3.1-Jev-Tiny,dst=/weights,readonly",
        "--mount", f"type=bind,src={root}/examples,dst=/examples,readonly",
        "--mount", f"type=bind,src={inputs.resolve()},dst=/input,readonly",
        IMAGE,
    ]  # fmt: skip


@pytest.mark.parametrize(("counted", "cpus"), [(8, 8), (None, 1)], ids=["counted", "unknown"])
def test_the_container_may_use_every_cpu_unless_told(monkeypatch, counted, cpus):
    monkeypatch.setattr("os.cpu_count", lambda: counted)
    assert container.Limits() == container.Limits(cpus, container.DEFAULT_MEMORY)


def test_a_disposable_container_is_removed(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(container, "_docker", lambda *args: calls.append(args))
    with container.disposable(tmp_path, container.Limits()) as argv:
        name = argv[argv.index("--name") + 1]
    assert calls == [("rm", "--force", name)]


def test_a_docker_that_does_not_answer_is_reported(monkeypatch):
    def hang(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    monkeypatch.setattr(container.subprocess, "run", hang)
    with pytest.raises(PlaygroundError, match="did not answer"):
        DOCKER("version")


@pytest.fixture
def docker(monkeypatch):
    """Docker that may be running and may hold the image."""
    state = {"running": True, "built": True}
    monkeypatch.setattr(container.shutil, "which", lambda name: "/usr/local/bin/docker")

    def docker(*args):
        if args == ("version",):
            return subprocess.CompletedProcess(args, int(not state["running"]), "")
        assert args == ("image", "inspect", IMAGE)
        return subprocess.CompletedProcess(args, int(not state["built"]), "")

    monkeypatch.setattr(container, "_docker", docker)
    return state


@pytest.mark.parametrize(
    ("state", "advice"),
    [({"running": False}, "Start it"), ({"built": False}, "Run `make docker-build`")],
    ids=["stopped", "missing"],
)
def test_require_says_what_to_fix(docker, state, advice):
    docker.update(state)
    with pytest.raises(PlaygroundError, match=advice):
        container.require()


@pytest.mark.usefixtures("docker")
def test_require_accepts_the_image_of_this_version():
    container.require()
    assert f"qwen-audio-jev-playground:{version('qwen-audio-jev-playground')}" == IMAGE
