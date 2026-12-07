import contextlib
import sys

import pytest

from qwen_audio_jev_playground import container, protocol, tasks
from qwen_audio_jev_playground import session as sessions
from qwen_audio_jev_playground.exceptions import PlaygroundError


def test_a_failed_start_shows_only_the_end_of_the_log(tmp_path):
    log = tmp_path / "log"
    lines = "".join(f"line {n}\n" for n in range(sessions.TAIL_LINES + 5))
    log.write_bytes(b"\xff not text\n" + lines.encode())
    tail = sessions._tail(log).splitlines()
    assert tail == [f"line {n}" for n in range(5, sessions.TAIL_LINES + 5)]


SERVER = """
from qwen_audio_jev_playground.protocol import serve

def handle(request):
    if "clip" in request:
        return {"type": "noul", "noul": 0.75 if request["clip"] == "audios/a.wav" else 0.0}
    assert request["audio"] == "/input/turn.wav"
    if request["request"]["task"] != "noul":
        raise ValueError(request["request"]["question"])
    return {"type": "noul", "noul": 0.25}

serve(lambda: handle)
"""
SPEECH = bytes(2)  # The stand-in for the container never listens


LIMITS = container.Limits()


def _fake_session(monkeypatch, server):
    """Run `server` in place of the container, and list what was removed."""
    removed = []

    @contextlib.contextmanager
    def session(inputs, limits):
        yield [sys.executable, "-c", server]
        removed.append(inputs)

    monkeypatch.setattr(container, "disposable", session)
    return removed


@pytest.fixture
def session(monkeypatch):
    _fake_session(monkeypatch, SERVER)
    with sessions.InferenceSession(LIMITS) as session:
        session.start()
        yield session


def test_session_answers_a_recording(session):
    assert session.answer(tasks.template("sarcasm"), SPEECH).summary == "yes 0.250"


def test_session_reports_what_it_cannot_answer(session):
    with pytest.raises(PlaygroundError, match="ValueError: Which emotion"):
        session.answer(tasks.template("emotion"), SPEECH)


def test_session_answers_a_bundled_clip_by_its_path(session):
    assert session.answer_clip(tasks.template("sarcasm"), "audios/a.wav").summary == "yes 0.750"


def test_a_session_starts_only_once(session):
    with pytest.raises(RuntimeError, match="only be started once"):
        session.start()
    assert session.answer_clip(tasks.template("sarcasm"), "audios/a.wav").summary == "yes 0.750"


def test_nothing_is_recorded_before_the_session_starts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with sessions.InferenceSession(LIMITS) as session, pytest.raises(RuntimeError, match="start"):
        session.answer(tasks.template("sarcasm"), SPEECH)
    assert not list(tmp_path.iterdir())


def test_session_reports_the_log_of_a_container_that_never_starts(monkeypatch):
    _fake_session(monkeypatch, "import sys; sys.stderr.write('out of memory')")
    with (
        sessions.InferenceSession(LIMITS) as session,
        pytest.raises(PlaygroundError, match="out of memory"),
    ):
        session.start()


def test_a_container_that_hangs_is_removed_and_no_longer_asked(monkeypatch):
    removed = _fake_session(monkeypatch, "import sys; print('READY', flush=True); sys.stdin.read()")
    monkeypatch.setattr(protocol, "REPLY_TIMEOUT_S", 0.2)
    with sessions.InferenceSession(LIMITS) as session:
        session.start()
        with pytest.raises(PlaygroundError, match="did not answer"):
            session.answer(tasks.template("sarcasm"), SPEECH)
        assert len(removed) == 1
        with pytest.raises(PlaygroundError, match="exited"):
            session.answer(tasks.template("sarcasm"), SPEECH)


def test_a_session_closed_before_it_starts_runs_no_container(monkeypatch):
    removed = _fake_session(monkeypatch, SERVER)
    session = sessions.InferenceSession(LIMITS)
    session.close()
    session.close()
    with pytest.raises(PlaygroundError, match="exited"):
        session.start()
    assert not removed


def test_a_recording_that_cannot_be_saved_says_why(session, monkeypatch):
    def full(path, pcm):
        raise OSError("disk full")

    monkeypatch.setattr(sessions, "write_wav", full)
    with pytest.raises(PlaygroundError, match="could not be saved: disk full"):
        session.answer(tasks.template("sarcasm"), SPEECH)
