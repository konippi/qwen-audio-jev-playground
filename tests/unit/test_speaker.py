import wave

import pytest

from qwen_audio_jev_playground import speaker
from qwen_audio_jev_playground.exceptions import PlaygroundError

SOUND = bytes(range(10))


class Stream:
    """A stand-in for an output stream that remembers how it was opened and what was done to it."""

    def __init__(self, **settings):
        self.settings, self.did = settings, []

    def __getattr__(self, name):
        return lambda: self.did.append(name)


class Sound:
    """A stand-in for the sounddevice module that keeps the streams it opened."""

    PortAudioError = type("PortAudioError", (Exception,), {})
    CallbackStop = type("CallbackStop", (Exception,), {})

    def __init__(self, fault=None):
        self.fault, self.streams = fault, []

    def RawOutputStream(self, **settings):  # noqa: N802 the name sounddevice gives it
        if self.fault is not None:
            raise self.fault
        self.streams.append(stream := Stream(**settings))
        return stream


@pytest.fixture
def sound(monkeypatch):
    """Put a stand-in in place of sounddevice without loading it, which needs PortAudio."""

    def use(fault=None):
        monkeypatch.setitem(vars(speaker), "sounddevice", stand_in := Sound(fault))
        return stand_in

    return use


def _clip(path, sample_bytes=2):
    with wave.open(str(path), "wb") as clip:
        clip.setparams((1, sample_bytes, 48000, 0, "NONE", "not compressed"))
        clip.writeframes(SOUND)
    return path


def test_a_clip_plays_as_it_was_recorded_and_ends_in_silence(sound, tmp_path):
    opened = sound()
    speaker.Speaker().play(_clip(tmp_path / "a.wav"))
    (stream,) = opened.streams
    feed = stream.settings.pop("callback")
    assert stream.settings == {"samplerate": 48000, "channels": 1, "dtype": "int16"}
    assert stream.did == ["start"]
    blocks = [bytearray(b"\xff" * 4) for _ in range(3)]
    for block in blocks[:2]:
        feed(block, 2, None, None)
    with pytest.raises(opened.CallbackStop):
        feed(blocks[2], 2, None, None)
    assert b"".join(blocks) == SOUND + bytes(2)


def test_playing_again_stops_the_clip_before(sound, tmp_path):
    opened, playing = sound(), speaker.Speaker()
    playing.play(_clip(tmp_path / "a.wav"))
    playing.play(_clip(tmp_path / "b.wav"))
    first, second = opened.streams
    assert (first.did, second.did) == (["start", "abort", "close"], ["start"])
    playing.stop()
    playing.stop()
    assert second.did == ["start", "abort", "close"]


@pytest.mark.parametrize(
    ("make", "fault", "reason"),
    [
        (lambda path: path, None, "No such file"),
        (lambda path: path.write_text("words, not sound") and path, None, "RIFF"),
        (lambda path: path.write_text("RIFF") and path, None, "EOFError"),
        (lambda path: _clip(path, sample_bytes=1), None, "not 16 bit PCM"),
        (_clip, Sound.PortAudioError("Invalid sample rate"), "Invalid sample rate"),
    ],
    ids=["missing", "not-a-wav", "cut-short", "eight-bit", "refused-by-the-speakers"],
)
def test_a_clip_that_cannot_play_is_reported_and_leaves_the_speaker_usable(
    sound, tmp_path, make, fault, reason
):
    sound(fault)
    playing = speaker.Speaker()
    with pytest.raises(PlaygroundError, match=rf"Could not play a\.wav: .*{reason}"):
        playing.play(make(tmp_path / "a.wav"))
    playing.stop()
