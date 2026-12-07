"""The model kept running in the inference container."""

import collections
import contextlib
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from qwen_audio_jev_playground import answers, container, contract, protocol
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.pcm import write_wav
from qwen_audio_jev_playground.tasks import Request

TAIL_LINES = 20  # Enough of the container log to show why it failed
RECORDING_FILE = "turn.wav"


@dataclass(frozen=True, slots=True)
class _Running:
    """The started container's client and the folder it reads recordings from."""

    client: protocol.Client
    inputs: Path


class InferenceSession:
    """The inference container kept running so the model loads once."""

    def __init__(self, limits: container.Limits) -> None:
        self._limits = limits
        self._resources = contextlib.ExitStack()
        self._lock = threading.Lock()
        self._closed = False
        self._begun = False
        self._started: _Running | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def start(self) -> None:
        """Start the container and wait until the model is loaded."""
        with self._lock:
            if self._closed:
                raise PlaygroundError(protocol.EXITED_MESSAGE)
            if self._begun:
                raise RuntimeError("a session can only be started once")
            self._begun = True
            temporary = tempfile.TemporaryDirectory(prefix=container.NAME_PREFIX)
            inputs = Path(self._resources.enter_context(temporary))
            argv = self._resources.enter_context(container.disposable(inputs, self._limits))
            log = inputs / "server.log"
            client = self._resources.enter_context(
                protocol.Client(argv, stderr=self._resources.enter_context(log.open("w")))
            )
        try:
            client.wait_ready()
        except PlaygroundError as exc:
            raise PlaygroundError(f"{exc}\n{_tail(log)}".rstrip()) from exc
        self._started = _Running(client, inputs)

    def answer(self, request: Request, pcm: bytes) -> answers.Verdict:
        """The model's verdict on `pcm` for the question in `request`."""
        try:
            write_wav(self._running.inputs / RECORDING_FILE, pcm)
        except OSError as exc:
            raise PlaygroundError(f"The recording could not be saved: {exc}") from exc
        return self._ask(request, {contract.AUDIO_KEY: str(contract.INPUTS_DIR / RECORDING_FILE)})

    def answer_clip(self, request: Request, clip: str) -> answers.Verdict:
        """The model's verdict on the example `clip` for the question in `request`."""
        return self._ask(request, {contract.CLIP_KEY: clip})

    def close(self) -> None:
        """Stop the container and remove the recording."""
        with self._lock:
            self._closed = True
            self._resources.close()

    @property
    def _running(self) -> _Running:
        """The started container, which `start` must have made."""
        if self._closed:
            raise PlaygroundError(protocol.EXITED_MESSAGE)
        if self._started is None:
            raise RuntimeError("start() has not been called")
        return self._started

    def _ask(self, request: Request, audio: dict[str, str]) -> answers.Verdict:
        """The verdict in the container's answer to `request` about `audio`."""
        try:
            answer = self._running.client.ask({contract.QUESTION_KEY: dict(request), **audio})
            return answers.verdict(answers.Kind(request["task"]), answer)
        except protocol.UnresponsiveError:
            self.close()
            raise


def _tail(log: Path) -> str:
    """The last lines written to `log`, or nothing once it is removed."""
    try:
        with log.open(errors="replace") as lines:
            return "".join(collections.deque(lines, maxlen=TAIL_LINES)).rstrip()
    except OSError:
        return ""
