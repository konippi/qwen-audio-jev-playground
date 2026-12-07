"""READY, then one reply per JSON request, between the playground and the inference container."""

import json
import logging
import os
import selectors
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from typing import IO, Any, Self, TextIO, TypedDict

from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.fs import to_json_line

READY = "READY"
START_TIMEOUT_S = 300  # For the model to load, which is slow the first time an image runs
REPLY_TIMEOUT_S = 120  # For one answer, far longer than the model needs for a recording
STOP_TIMEOUT_S = 30  # For the model to finish its last reply once stdin closes
CHUNK_BYTES = 65536
EXITED_MESSAGE = "The inference container exited."

type Handler = Callable[[dict[str, Any]], Any]

logger = logging.getLogger(__name__)


class UnresponsiveError(PlaygroundError):
    """The server sent nothing in time, so it was killed."""


class Reply(TypedDict, total=False):
    """What the handler returned, or the error it raised."""

    answer: Any
    error: str


def serve(load: Callable[[], Handler], requests: TextIO = sys.stdin) -> None:
    """Reply to each request from `requests` with what the handler from `load` returns or raises."""
    replies = _claim_stdout()
    handle = load()
    replies.write(f"{READY}\n")
    for line in requests:
        try:
            reply = Reply(answer=handle(json.loads(line)))
        except Exception as exc:
            logger.exception("The request failed.")
            reply = Reply(error=f"{type(exc).__name__}: {exc}")
        replies.write(to_json_line(reply))


def _claim_stdout() -> TextIO:
    """Keep stdout for replies and send whatever else is printed there to stderr."""
    sys.stdout.flush()
    replies = os.fdopen(os.dup(sys.stdout.fileno()), "w", buffering=1, encoding="utf-8")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    return replies


class Client:
    """A client for `serve` running in a subprocess."""

    def __init__(self, argv: Sequence[str], stderr: IO[str] | None = None) -> None:
        self._process = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr,
            start_new_session=True,
        )
        self._stdin = _piped(self._process.stdin)
        self._stdout = _piped(self._process.stdout)
        self._readable = selectors.DefaultSelector()
        self._readable.register(self._stdout, selectors.EVENT_READ)
        self._unread = b""
        self._ready = False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def wait_ready(self) -> None:
        """Wait until the server is READY."""
        late = f"The inference container did not start within {START_TIMEOUT_S:g} s."
        if self._line(START_TIMEOUT_S, late) != READY:
            raise PlaygroundError("The inference container exited during startup.")
        self._ready = True

    def close(self) -> None:
        """Let the server finish its last reply, then stop it, or at once while it starts."""
        try:
            self._stdin.close()
            self._process.wait(timeout=STOP_TIMEOUT_S if self._ready else 0)
        except BrokenPipeError, subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        finally:
            self._readable.close()
            self._stdout.close()

    def ask(self, request: Mapping[str, Any]) -> Any:
        """Send `request` and return the answer, or raise the error the server replied with."""
        if self._process.poll() is not None:
            raise PlaygroundError(EXITED_MESSAGE)
        try:
            self._stdin.write(to_json_line(request).encode())
            self._stdin.flush()
        except BrokenPipeError:
            raise PlaygroundError(EXITED_MESSAGE) from None
        late = f"The inference container did not answer within {REPLY_TIMEOUT_S:g} s."
        if (line := self._line(REPLY_TIMEOUT_S, late)) is None:
            raise PlaygroundError(EXITED_MESSAGE)
        try:
            reply = json.loads(line)
        except ValueError:
            reply = None
        match reply:
            case {"error": str(error)}:
                raise PlaygroundError(error)
            case {"answer": answer}:
                return answer
            case _:
                raise PlaygroundError(f"The inference container sent an unexpected line: {line!r}")

    def _line(self, timeout: float, late: str) -> str | None:
        """The server's next line, or none once it exits, failing with `late` after `timeout`."""
        deadline = time.monotonic() + timeout
        while b"\n" not in self._unread:
            try:
                readable = self._readable.select(max(deadline - time.monotonic(), 0))
                chunk = os.read(self._stdout.fileno(), CHUNK_BYTES) if readable else None
            except OSError, ValueError:
                return None
            if chunk is None:
                self._process.kill()
                raise UnresponsiveError(late)
            if not chunk:
                return None
            self._unread += chunk
        line, _, self._unread = self._unread.partition(b"\n")
        return line.decode(errors="replace")


def _piped(stream: IO[bytes] | None) -> IO[bytes]:
    """The `stream` of a process, which one started with pipes has."""
    if stream is None:
        raise RuntimeError("the process was started without a pipe")
    return stream
