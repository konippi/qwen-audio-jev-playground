import subprocess
import sys
from functools import partial

import pytest
from rich.text import Text
from typer.testing import CliRunner

from qwen_audio_jev_playground import container, examples, microphone, questions
from qwen_audio_jev_playground.cli import app


@pytest.fixture
def preflight(monkeypatch, tmp_path):
    """The checks before the playground starts, which pass and are listed, with nothing saved."""
    monkeypatch.setattr(questions, "Store", partial(questions.Store, tmp_path / "questions.json"))
    ran = []
    for module, name in [(microphone, "require"), (container, "require"), (examples, "ensure")]:
        monkeypatch.setattr(module, name, lambda step=f"{module.__name__}.{name}": ran.append(step))
    return ran


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--task", "nope"], "'nope' is not a known task"),
        (["--task", "streaming_vad"], "needs a stream or several recordings"),
        (["--log-level", "loud"], "loud"),
        (["--cpus", "0"], "'--cpus'"),
        (["eval"], "unexpected extra argument"),
    ],
    ids=["unknown-task", "task-needing-a-stream", "bad-log-level", "no-cpus", "no-commands"],
)
@pytest.mark.usefixtures("preflight")
def test_usage_errors(args, message):
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2
    assert message in Text.from_ansi(result.output).plain.lower()


def test_the_tools_are_checked_before_anything_is_downloaded(preflight):
    CliRunner().invoke(app, ["--task", "nope"])
    package = "qwen_audio_jev_playground"
    assert preflight == [
        f"{package}.microphone.require",
        f"{package}.container.require",
        f"{package}.examples.ensure",
    ]


def test_lazy_imports():
    heavy = {
        "torch",
        "transformers",
        "qwen_audio_jev",
        "huggingface_hub",
        "pydantic",
        "textual",
        "sounddevice",
    }
    code = f"import sys, qwen_audio_jev_playground.cli\nprint(sorted({heavy!r} & set(sys.modules)))"
    output = subprocess.check_output([sys.executable, "-c", code], text=True)
    assert output.strip() == "[]"


def test_runtime_failures_are_one_line_errors(monkeypatch):
    monkeypatch.setattr(microphone, "require", lambda: None)
    monkeypatch.setattr("shutil.which", lambda name: None)
    result = CliRunner().invoke(app, ["--task", "sarcasm"])
    assert result.exit_code == 1
    assert result.output.strip() == "Error: Docker is required. Install it and start it."


@pytest.mark.usefixtures("preflight")
@pytest.mark.parametrize("device", ["3", "²"], ids=["index", "superscript"])
def test_an_unknown_microphone_stops_the_playground(monkeypatch, device):
    monkeypatch.setattr(microphone, "devices", lambda: ["USB"])
    result = CliRunner().invoke(app, ["--device", device])
    assert result.exit_code == 1
    assert result.output.strip() == f"Error: No microphone {device!r}. Choose from USB."
