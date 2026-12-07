import itertools
import os
import shutil
import subprocess
import sys
import threading
import time
import wave
from contextlib import contextmanager
from pathlib import Path

import pytest
from hypothesis import settings

from qwen_audio_jev_playground import config, container, examples, tasks, verification, weights
from qwen_audio_jev_playground import pcm as pcms
from qwen_audio_jev_playground.exceptions import PlaygroundError

ROOT = Path(__file__).resolve().parents[1]

settings.register_profile("default", deadline=None)
settings.register_profile("mutation-test", settings.get_profile("ci"), max_examples=20)


@pytest.fixture(autouse=True)
def _at_root(monkeypatch):
    """Run from the repo root with a wide terminal."""
    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("COLUMNS", "200")


@pytest.fixture(scope="session", autouse=True)
def catalog(tmp_path_factory):
    """Read the task catalog from a copy of the SDK checkout, so only e2e tests download it."""
    copy = tmp_path_factory.mktemp("cache") / "examples"
    shutil.copytree(ROOT / "third_party/qwen-audio-jev/examples", copy)
    (copy / verification.MARKER_FILE).write_text(config.example_source().revision)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(config, "EXAMPLES_DIR", copy)
        yield


def _unavailable(reason):
    """Skip on a laptop, but fail in CI so a missing tool cannot pass silently."""
    if os.environ.get("CI"):
        pytest.fail(reason, pytrace=False)
    pytest.skip(reason)


@pytest.fixture(scope="session")
def sdk_checkout():
    """The SDK as git checked it out, which a source archive of this repo does not hold."""
    if not (ROOT / "third_party/qwen-audio-jev/.git").exists():
        _unavailable("The SDK is not a git checkout. Run git submodule update --init.")


@pytest.fixture(scope="session")
def image():
    try:
        container.require()
    except PlaygroundError as exc:
        _unavailable(str(exc))


@pytest.fixture(scope="session")
def model(image):
    if not (weights.ready() and examples.ready()):
        _unavailable("The weights and examples are not downloaded. Run make downloads.")


@pytest.fixture
def cli():
    """Run this venv's installed command, never another copy on PATH, as pip and black do."""
    command = Path(sys.executable).with_name(config.DIST_NAME)

    def run(*args):
        return subprocess.run(
            [command, *args], capture_output=True, text=True, timeout=30, check=False
        )

    return run


@pytest.fixture
def clip():
    """The audio of a task's first example clip."""
    return lambda task="emotion": tasks.clip(tasks.describe(task).examples[0].clip)


@pytest.fixture
def pcm():
    """A clip as the PCM the microphone would hand over."""

    def read(path):
        with wave.open(str(path)) as audio:
            form = (audio.getframerate(), audio.getnchannels(), audio.getsampwidth())
            assert form == (pcms.SAMPLE_RATE, pcms.CHANNELS, pcms.BYTES_PER_SAMPLE)
            return audio.readframes(audio.getnframes())

    return read


@pytest.fixture
def playing(pcm):
    """A capture that hands over the clip at `path` in real time, looped, as a microphone would."""

    def of(path):
        sound, size = pcm(path), pcms.CHUNK_MS * pcms.BYTES_PER_MS

        @contextmanager
        def capture(_device, hear):
            left = threading.Event()

            def play():
                for start in itertools.cycle(range(0, len(sound), size)):
                    if left.wait(pcms.CHUNK_MS / 1000):
                        return
                    hear(sound[start : start + size])

            player = threading.Thread(target=play)
            player.start()
            try:
                yield
            finally:
                left.set()
                player.join()

        return capture

    return of


@pytest.fixture
def until():
    """Wait for `condition` without sleeping a fixed time, as harlequin and oterm do."""

    async def wait(pilot, condition, within=5):
        deadline = time.monotonic() + within
        while not condition():
            assert time.monotonic() < deadline, "timed out"
            await pilot.pause(0.01)

    return wait
