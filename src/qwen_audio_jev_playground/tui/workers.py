"""Blocking calls to the session, microphone and speakers that report back as messages."""

import contextlib
from collections.abc import Callable
from pathlib import Path

from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.tasks import Example, Request
from qwen_audio_jev_playground.tui.messages import (
    Answered,
    Failed,
    Heard,
    LoadFailed,
    MicrophoneFailed,
    PlayFailed,
    Ready,
    Result,
)
from qwen_audio_jev_playground.tui.protocols import Microphone, Session, Speaker
from qwen_audio_jev_playground.tui.turns import Ask

type Post = Callable[[Result], object]


def start(session: Session, post: Post) -> None:
    """Start `session` and report whether it is ready."""
    try:
        session.start()
    except PlaygroundError as exc:
        post(LoadFailed(exc))
    else:
        post(Ready())


def capture(microphone: Microphone, cancelled: Callable[[], bool], post: Post) -> None:
    """Report each microphone level until `cancelled` or the microphone closes."""
    try:
        with contextlib.closing(microphone.levels()) as levels:
            for level in levels:
                if cancelled():
                    return
                post(Heard(level))
    except PlaygroundError as exc:
        if not cancelled():
            post(MicrophoneFailed(exc))


def play(speaker: Speaker, clip: Path, post: Post) -> None:
    """Play `clip`, which takes as long as the speakers take to start, and report a failure."""
    try:
        speaker.play(clip)
    except PlaygroundError as exc:
        post(PlayFailed(exc))


def answer(session: Session, ask: Ask, request: Request, pcm: bytes, post: Post) -> None:
    """Report the verdict on `pcm` for `ask`, whose question is in `request`."""
    try:
        post(Answered(ask, session.answer(request, pcm)))
    except PlaygroundError as exc:
        post(Failed(ask, exc))


def answer_example(session: Session, ask: Ask, example: Example, post: Post) -> None:
    """Report the verdict on `example`, which is what `ask` points at."""
    try:
        post(Answered(ask, session.answer_clip(example.request, example.clip)))
    except PlaygroundError as exc:
        post(Failed(ask, exc))
