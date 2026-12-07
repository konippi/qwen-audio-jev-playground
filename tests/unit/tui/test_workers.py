from pathlib import Path

import pytest

from qwen_audio_jev_playground.answers import ChoiceResult
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.tasks import Example
from qwen_audio_jev_playground.tui import workers
from qwen_audio_jev_playground.tui.messages import (
    Answered,
    Failed,
    Heard,
    LoadFailed,
    MicrophoneFailed,
    PlayFailed,
    Ready,
)
from qwen_audio_jev_playground.tui.turns import Ask

ASK = {"question": "Which?"}
VOICE, CLIP = Ask("emotion"), Ask("emotion", 2)
EXAMPLE = Example(request=ASK, clip="audios/1.wav", target="joy", source="CREMA-D", seconds=2.0)


class Session:
    def __init__(self, error=None):
        self.error = error

    def start(self):
        self._check()

    def answer(self, request, pcm):
        return self._said(request, pcm.decode())

    def answer_clip(self, request, clip):
        return self._said(request, clip)

    def _said(self, request, heard):
        self._check()
        return ChoiceResult(f"{request['question']}:{heard}", ())

    def _check(self):
        if self.error:
            raise PlaygroundError(self.error)


class Microphone:
    def __init__(self, levels, error=None):
        self._levels = levels
        self.error = error

    def levels(self):
        yield from self._levels
        if self.error:
            raise PlaygroundError(self.error)


class Speaker:
    def __init__(self, error=None):
        self.error = error

    def play(self, path):
        if self.error:
            raise PlaygroundError(self.error)


def run(job, *args):
    posted = []
    job(*args, posted.append)
    return posted


def describe(message):
    match message:
        case Ready():
            return "ready"
        case LoadFailed(error=error):
            return f"not loaded {error}"
        case Heard(level=level):
            return f"heard {level}"
        case Answered(ask=Ask(task, example), verdict=verdict):
            return f"answered {task} {example} {verdict.summary}"
        case Failed(ask=Ask(task, example), error=error):
            return f"failed {task} {example} {error}"
        case MicrophoneFailed(error=error):
            return f"microphone failed {error}"
        case PlayFailed(error=error):
            return f"not played {error}"


@pytest.mark.parametrize(
    ("job", "args", "expected"),
    [
        (workers.start, (Session(),), ["ready"]),
        (workers.start, (Session("no image"),), ["not loaded no image"]),
        (workers.answer, (Session(), VOICE, ASK, b"hi"), ["answered emotion None Which?:hi"]),
        (workers.answer, (Session("x"), VOICE, ASK, b""), ["failed emotion None x"]),
        (
            workers.answer_example,
            (Session(), CLIP, EXAMPLE),
            ["answered emotion 2 Which?:audios/1.wav"],
        ),
        (workers.answer_example, (Session("gone"), CLIP, EXAMPLE), ["failed emotion 2 gone"]),
        (workers.capture, (Microphone([0.1, 0.2]), lambda: False), ["heard 0.1", "heard 0.2"]),
        (
            workers.capture,
            (Microphone([0.1], "unplugged"), lambda: False),
            ["heard 0.1", "microphone failed unplugged"],
        ),
        (workers.capture, (Microphone([0.1, 0.2]), lambda: True), []),
        (workers.capture, (Microphone([], "closed"), lambda: True), []),
        (workers.play, (Speaker(), Path("a.wav")), []),
        (workers.play, (Speaker("no speakers"), Path("a.wav")), ["not played no speakers"]),
    ],
    ids=[
        "start",
        "start-failed",
        "answer",
        "answer-failed",
        "answer-example",
        "answer-example-failed",
        "capture",
        "capture-failed",
        "capture-cancelled",
        "cancelled-with-error",
        "play",
        "play-failed",
    ],
)
def test_jobs_report_what_happened(job, args, expected):
    assert [describe(m) for m in run(job, *args)] == expected
