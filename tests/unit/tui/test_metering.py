import pytest

from qwen_audio_jev_playground.tui.metering import FALL_PER_CHUNK, Reading


def test_the_level_rises_at_once_and_falls_at_the_release_rate():
    loud = Reading().after(1.0)
    assert loud.level == 1.0
    assert loud.after(0.0).level == pytest.approx(1.0 - FALL_PER_CHUNK)


@pytest.mark.parametrize(("silent_chunks", "held"), [(29, True), (30, False)])
def test_the_peak_is_held_for_a_moment(silent_chunks, held):
    reading = Reading().after(0.8)
    for _ in range(silent_chunks):
        reading = reading.after(0.0)
    assert (reading.peak == 0.8) is held
