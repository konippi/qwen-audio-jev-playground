import contextlib

import pytest

from qwen_audio_jev_playground import microphone, pcm
from qwen_audio_jev_playground.exceptions import PlaygroundError

NAMES = ["ZoomAudioDevice", "MacBook Pro Microphone"]
LISTED = [
    {"name": "ZoomAudioDevice", "max_input_channels": 2},
    {"name": "MacBook Pro Speakers", "max_input_channels": 0},
    {"name": "MacBook Pro Microphone", "max_input_channels": 1},
]


class Sound:
    """A stand-in for the sounddevice module that records how a stream was opened."""

    PortAudioError = type("PortAudioError", (Exception,), {})

    def __init__(self, fault=None):
        self.fault, self.opened = fault, {}

    def query_devices(self):
        if isinstance(self.fault, OSError):
            raise self.fault
        return LISTED

    def RawInputStream(self, **settings):  # noqa: N802 the name sounddevice gives it
        if self.fault is not None:
            raise self.fault
        self.opened = settings
        return contextlib.nullcontext()


@pytest.fixture
def sound(monkeypatch):
    """Put a stand-in in place of sounddevice without loading it, which needs PortAudio."""

    def use(fault=None):
        monkeypatch.setitem(vars(microphone), "sounddevice", stand_in := Sound(fault))
        return stand_in

    return use


def feeding(*chunks, fault=None):
    """A capture that hands over `chunks` at once, or fails with `fault`."""

    @contextlib.contextmanager
    def capture(_device, hear):
        if fault is not None:
            raise fault
        for chunk in chunks:
            hear(chunk)
        yield

    return capture


def test_only_the_devices_that_record_are_listed_in_the_order_of_the_system(sound):
    sound()
    assert microphone.devices() == NAMES


def test_the_playground_needs_the_audio_library_to_load(sound):
    sound()
    microphone.require()
    sound(OSError("PortAudio library not found"))
    with pytest.raises(PlaygroundError, match=r"did not load: PortAudio library not found"):
        microphone.require()


@pytest.mark.parametrize(
    ("device", "name"),
    [
        (None, None),
        ("1", "MacBook Pro Microphone"),
        ("ZoomAudioDevice", "ZoomAudioDevice"),
    ],
)
def test_a_device_is_named_by_name_or_index(device, name):
    assert microphone.resolve(device, NAMES) == name


@pytest.mark.parametrize(("device", "shown"), [(None, "System default"), ("USB", "USB")])
def test_the_system_default_is_named_for_people(device, shown):
    assert microphone.label(device) == shown


@pytest.mark.parametrize("device", ["2", "Headset"])
def test_an_unknown_device_lists_the_choices(device):
    with pytest.raises(PlaygroundError, match="Choose from ZoomAudioDevice, MacBook Pro"):
        microphone.resolve(device, NAMES)


@pytest.mark.parametrize(
    ("device", "index"),
    [(None, None), ("MacBook Pro Microphone", 2)],
    ids=["system", "named"],
)
def test_capture_opens_a_low_latency_16khz_mono_stream_of_the_device(sound, device, index):
    library, heard = sound(), []
    with microphone.capture(device, heard.append):
        library.opened.pop("callback")(memoryview(b"chunk"), 5, None, None)
    assert heard == [b"chunk"]
    assert library.opened == {
        "samplerate": pcm.SAMPLE_RATE,
        "blocksize": pcm.SAMPLE_RATE * pcm.CHUNK_MS // 1000,
        "device": index,
        "channels": 1,
        "dtype": "int16",
        "latency": "low",
    }


def test_capture_says_why_the_device_did_not_open(sound):
    sound(Sound.PortAudioError("Internal PortAudio error"))
    with (
        pytest.raises(PlaygroundError, match=r"could not be opened(.|\n)*Internal PortAudio error"),
        microphone.capture(None, print),
    ):
        pass


def test_capture_refuses_a_device_that_is_no_longer_listed(sound):
    sound()
    with (
        pytest.raises(PlaygroundError, match="The microphone 'USB' is gone"),
        microphone.capture("USB", print),
    ):
        pass


def test_microphone_keeps_only_audio_between_record_and_stop():
    with microphone.Microphone(None, feeding(b"before", b"held", b"more", b"after")) as mic:
        levels = mic.levels()
        next(levels)
        mic.record()
        next(levels)
        next(levels)
        assert mic.stop() == b"heldmore"
        next(levels)
        assert mic.stop() == b""


def test_microphone_ends_quietly_when_closed():
    mic = microphone.Microphone(None, feeding(b"chunk"))
    levels = mic.levels()
    next(levels)
    mic.close()
    assert list(levels) == []


def test_a_microphone_that_goes_silent_has_stopped(monkeypatch):
    monkeypatch.setattr(microphone, "STALL_TIMEOUT_S", 0.01)
    with (
        microphone.Microphone(None, feeding(b"chunk")) as mic,
        pytest.raises(PlaygroundError, match="The microphone stopped"),
    ):
        list(mic.levels())


def test_microphone_passes_on_why_the_capture_failed():
    capture = feeding(fault=PlaygroundError("no signal"))
    with (
        microphone.Microphone("USB", capture) as mic,
        pytest.raises(PlaygroundError, match="no signal"),
    ):
        list(mic.levels())


def test_a_microphone_opens_its_own_device_by_default(sound):
    library = sound()
    mic = microphone.Microphone("ZoomAudioDevice")
    levels = mic.levels()
    mic.close()
    assert (list(levels), library.opened["device"]) == ([], 0)
