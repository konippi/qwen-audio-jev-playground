import itertools

import pytest

from qwen_audio_jev_playground import microphone
from qwen_audio_jev_playground import pcm as pcms
from qwen_audio_jev_playground.exceptions import PlaygroundError

CHUNK_BYTES = pcms.CHUNK_MS * pcms.BYTES_PER_MS


@pytest.fixture
def names():
    """The microphones of this machine, skipping where there is none, as on a CI runner."""
    try:
        found = microphone.devices()
    except OSError as exc:
        pytest.skip(str(exc))
    if not found:
        pytest.skip("no microphone")
    return found


def test_a_real_microphone_hands_over_whole_chunks_of_16khz_pcm(names):
    with microphone.Microphone(names[0]) as mic:
        levels = mic.levels()
        next(levels)
        mic.record()
        heard = list(itertools.islice(levels, pcms.MIN_TAKE_MS // pcms.CHUNK_MS))
        pcm = mic.stop()
    assert len(pcm) == len(heard) * CHUNK_BYTES
    assert all(0 <= level <= 1 for level in heard)
    assert list(levels) == []


@pytest.mark.usefixtures("names")
def test_the_system_default_microphone_opens():
    with microphone.Microphone(None) as mic:
        assert 0 <= next(mic.levels()) <= 1


@pytest.mark.usefixtures("names")
def test_a_microphone_that_is_gone_says_so():
    with (
        microphone.Microphone("no such microphone") as mic,
        pytest.raises(PlaygroundError, match="'no such microphone' is gone"),
    ):
        next(mic.levels())
