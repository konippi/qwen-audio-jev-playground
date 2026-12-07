from qwen_audio_jev_playground.tui.widgets import RecordingTimer


async def test_a_take_is_timed_from_zero_and_its_length_kept(host, clock):
    timer = RecordingTimer()
    async with host(timer).run_test():
        timer.elapsed = 42.0
        timer.recording = True
        assert (str(timer.render()), timer.has_class("-recording")) == ("00:00.0", True)
        clock[0] += 67.38
        timer.recording = False
        assert (str(timer.render()), timer.has_class("-recording")) == ("01:07.3", False)
