import contextlib
import sys

import pytest

from qwen_audio_jev_playground import protocol
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.protocol import Client, UnresponsiveError

SERVER = """
from qwen_audio_jev_playground.protocol import serve

def handle(request):
    print("a library prints", request)
    return request["value"]

serve(lambda: handle)
"""


@contextlib.contextmanager
def client(server, stderr=None):
    with Client([sys.executable, "-c", server], stderr) as running:
        running.wait_ready()
        yield running


def test_client_round_trip():
    with client(SERVER) as running:
        assert running.ask({"value": 1}) == 1
        with pytest.raises(PlaygroundError, match="KeyError: 'value'"):
            running.ask({})
        assert running.ask({"value": {"error": "still serving"}}) == {"error": "still serving"}
        long = "é" * 2 * protocol.CHUNK_BYTES
        assert running.ask({"value": long}) == long


def test_what_is_printed_while_loading_or_answering_joins_the_log(tmp_path):
    server = SERVER.replace("lambda: handle", "lambda: print('loading') or handle")
    with (tmp_path / "log").open("w+") as log:
        with client(server, log) as running:
            assert running.ask({"value": 1}) == 1
        log.seek(0)
        assert log.read().splitlines() == ["loading", "a library prints {'value': 1}"]


def test_client_reports_a_broken_reply():
    server = "print('READY', flush=True); input(); print('Loading...')"
    with client(server) as running, pytest.raises(PlaygroundError, match="Loading"):
        running.ask({"value": 1})


@pytest.mark.parametrize(
    "server",
    ["print('READY', flush=True)", "import time; time.sleep(0.2)", "print('Loading...')"],
    ids=["after-ready", "during-startup", "before-ready"],
)
def test_client_reports_a_server_that_exits(server):
    with pytest.raises(PlaygroundError, match="exited"), client(server) as running:
        running.ask({"value": 1})


@pytest.mark.parametrize(
    ("server", "limit", "action"),
    [
        ("import sys; sys.stdin.read()", "START_TIMEOUT_S", "start"),
        ("import sys; print('READY', flush=True); sys.stdin.read()", "REPLY_TIMEOUT_S", "answer"),
    ],
    ids=["loading", "answering"],
)
def test_a_server_that_hangs_is_stopped(monkeypatch, server, limit, action):
    monkeypatch.setattr(protocol, limit, 0.2)
    with (
        pytest.raises(UnresponsiveError, match=f"did not {action} within 0.2 s"),
        client(server) as running,
    ):
        running.ask({"value": 1})


def test_a_server_closed_while_it_starts_is_stopped_at_once():
    with Client([sys.executable, "-c", "import time; time.sleep(60)"]) as starting:
        process = starting._process
    assert process.returncode is not None
