import json
import subprocess

import pytest

from qwen_audio_jev_playground import config, container, questions
from qwen_audio_jev_playground.answers import Kind

SAME_LIMITS = """
import json, sys
from qwen_audio_jev.protocol import criteria_for, score_values_for

def accepted(request):
    criteria = criteria_for(request["task"], request["criteria"])
    if "score_values" in request:
        score_values_for(request["task"], criteria, request["score_values"])

built, refused = json.loads(sys.argv[1])
for request in built:
    accepted(request)
for request in refused:
    try:
        accepted(request)
    except ValueError:
        continue
    raise SystemExit(f"the SDK accepts {len(request['criteria'])} lines for {request['task']}")
"""


def _lines(count):
    return tuple(f"line {n}" for n in range(count))


@pytest.fixture
def python(image, tmp_path, monkeypatch):
    """Run Python code in the image under the restrictions the server runs under."""
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path)
    config.model_source().directory.mkdir()

    def run(code, *arguments):
        argv = container.run_argv(tmp_path, f"{container.NAME_PREFIX}test", container.Limits())
        at = argv.index(container.IMAGE)
        argv[at:at] = ["--entrypoint", "python"]
        return subprocess.run(
            [*argv, "-I", "-c", code, *arguments],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    return run


def test_the_image_runs_under_every_restriction(python):
    result = python("import torch, qwen_audio_jev, qwen_audio_jev_playground.server")
    assert result.returncode == 0, result.stderr


def test_the_question_form_and_the_sdk_agree_on_what_is_allowed(python):
    built = [questions.build(questions.Draft(Kind.NOUL, "Q"))]
    refused = []
    for kind, rule in questions.LINES.items():
        allowed = rule.allowed
        built += [
            questions.build(questions.Draft(kind, "Q", _lines(count)))
            for count in (allowed.start, allowed[-1])
        ]
        refused += [
            {"task": kind, "criteria": _lines(count)} for count in (allowed.start - 1, allowed.stop)
        ]
    result = python(SAME_LIMITS, json.dumps([built, refused]))
    assert result.returncode == 0, result.stderr
