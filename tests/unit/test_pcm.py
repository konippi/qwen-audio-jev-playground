import array
import wave

import pytest
from hypothesis import given
from hypothesis import strategies as st

from qwen_audio_jev_playground import pcm

LOUD = array.array("h", [9000, -9000] * pcm.SAMPLE_RATE).tobytes()


@pytest.mark.parametrize(
    ("sound", "expected"),
    [(b"", 0.0), (bytes(3200), 0.0), (array.array("h", [32767, -32767] * 800).tobytes(), 1.0)],
    ids=["empty", "silent", "full-scale"],
)
def test_level_spans_silence_to_full_scale(sound, expected):
    assert pcm.level(sound) == pytest.approx(expected, abs=1e-3)


@given(st.binary(), st.binary(max_size=1))
def test_level_is_within_its_scale_and_ignores_half_a_sample(sound, half):
    whole = sound[: len(sound) // pcm.BYTES_PER_SAMPLE * pcm.BYTES_PER_SAMPLE]
    assert 0 <= pcm.level(whole) == pcm.level(whole + half) <= 1


def test_level_grows_with_loudness():
    quiet = array.array("h", [300, -300] * 800).tobytes()
    assert 0 < pcm.level(quiet) < pcm.level(LOUD) < 1


@pytest.mark.parametrize(
    ("sound", "heard"),
    [
        (bytes(pcm.SAMPLE_RATE * 2), False),
        (array.array("h", [9000] * 1600).tobytes(), False),
        (LOUD + b"\x00", True),
    ],
    ids=["silent", "too-short", "speech"],
)
def test_is_heard_needs_enough_loud_audio(sound, heard):
    assert pcm.is_heard(sound) is heard


def test_write_wav_saves_16khz_mono(tmp_path):
    path = tmp_path / "turn.wav"
    pcm.write_wav(path, LOUD + b"\x00")
    with wave.open(str(path)) as wav:
        assert (wav.getnchannels(), wav.getframerate()) == (1, pcm.SAMPLE_RATE)
        assert wav.readframes(wav.getnframes()) == LOUD
