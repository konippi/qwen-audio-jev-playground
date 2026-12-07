import pytest

from qwen_audio_jev_playground.tui.metering import Reading
from qwen_audio_jev_playground.tui.widgets import LevelMeter
from qwen_audio_jev_playground.tui.widgets.level_meter import LED_COUNT


async def test_reset_goes_back_to_silence(host):
    meter = LevelMeter()
    async with host(meter).run_test():
        meter.add(0.8)
        meter.reset()
        assert meter.reading == Reading()
        assert meter.render().plain == "▯" * LED_COUNT


@pytest.mark.parametrize(
    ("level", "shown", "hidden"),
    [
        (0.2, [], ["success", "warning"]),
        (0.6, ["success"], ["warning"]),
        (1.0, ["success", "warning"], []),
    ],
    ids=["quiet", "good", "loud"],
)
async def test_lit_leds_are_coloured_by_how_loud_they_are(
    host, truecolor, foreground, level, shown, hidden
):
    meter = LevelMeter()
    app = host(meter)
    async with app.run_test():
        meter.add(level)
        rendered = truecolor(meter.render())
        lit = round(level * LED_COUNT)
        assert meter.render().plain == "▮" * lit + "▯" * (LED_COUNT - lit)
        assert all(foreground(app.theme_variables[name]) in rendered for name in shown)
        assert not any(foreground(app.theme_variables[name]) in rendered for name in hidden)
