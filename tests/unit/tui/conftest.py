import array
import io
import threading
import time
from functools import partial
from itertools import count, takewhile
from types import SimpleNamespace

import pytest
from rich.console import Console
from textual import events
from textual.app import App
from textual.color import Color
from textual.screen import Screen
from textual.widget import Widget

from qwen_audio_jev_playground import pcm, questions
from qwen_audio_jev_playground.answers import ChoiceResult, Kind
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.keyboard import KeyRepeat
from qwen_audio_jev_playground.tasks import Choice, Example, Score, Summary, YesOrNo
from qwen_audio_jev_playground.tui.app import PlaygroundApp
from qwen_audio_jev_playground.tui.push_to_talk import TalkState, tap_window
from qwen_audio_jev_playground.tui.screens import MainScreen
from qwen_audio_jev_playground.tui.widgets import recording_timer

VERDICT = ChoiceResult("neutral", (("neutral", 0.9), ("happy", 0.1)))
EXAMPLES = tuple(
    Example(
        request={
            "question_id": f"emotion-{i}",
            "question": f"Which emotion in clip {i}?",
            "task": Kind.CHOICE,
            "criteria": ["neutral", label],
        },
        clip=f"audios/{i}.wav",
        target=label,
        source="CREMA-D",
        seconds=2.0 + i,
    )
    for i, label in enumerate(["neutral", "happy", "sad"], 1)
)
SPEECH = array.array("h", [9000, -9000] * pcm.SAMPLE_RATE).tobytes()
DEVICES = ["Built-in", "USB"]  # Besides the default
CHUNK_S = 0.05  # How often the fake microphone reports, as a real 50 ms chunk does


class FakeSession:
    """Answers at once unless told to fail, and starts once `started` is set."""

    def __init__(self):
        self.started = threading.Event()
        self.started.set()
        self.fail_start = None
        self.fail = None
        self.asked = []

    def start(self):
        self.started.wait(5)
        if self.fail_start:
            raise PlaygroundError(self.fail_start)

    def answer(self, request, pcm):
        self.asked.append((request.get("question_id", request.get("question")), pcm))
        return self._answered()

    def answer_clip(self, request, clip):
        self.asked.append((request["question_id"], clip))
        return self._answered()

    def _answered(self):
        if self.fail:
            raise PlaygroundError(self.fail)
        return VERDICT


class FakeSpeaker:
    """Remembers what it played, and whether it was stopped since."""

    def __init__(self):
        self.played = []
        self.playing = False

    def play(self, path):
        self.played.append(path)
        self.playing = True

    def stop(self):
        self.playing = False


class FakeMicrophone:
    """Reports a loud level while recording until closed, or fails at once with `fail`."""

    def __init__(self, fail=None):
        self.closed = threading.Event()
        self.recording = False
        self.fail = fail
        self.take = SPEECH

    def levels(self):
        if self.fail:
            raise PlaygroundError(self.fail)
        while not self.closed.wait(CHUNK_S):
            yield 0.8 if self.recording else 0.1

    def record(self):
        self.recording = True

    def stop(self):
        self.recording = False
        return self.take

    def close(self):
        self.closed.set()


class FakeMicrophones:
    """Opens a FakeMicrophone per device, which fails for devices in `broken`."""

    def __init__(self):
        self.opened = []
        self.broken = set()

    def __call__(self, device):
        microphone = FakeMicrophone("no signal" if device in self.broken else None)
        self.opened.append((device, microphone))
        return microphone

    @property
    def devices(self):
        return [device for device, _ in self.opened]

    @property
    def current(self):
        return self.opened[-1][1]


class Host(App[str | None]):
    """Mount one widget, or push one screen and keep what it is dismissed with."""

    def __init__(self, child: Widget | Screen):
        super().__init__()
        self.child = child
        self.results = []

    def compose(self):
        if not isinstance(self.child, Screen):
            yield self.child

    def on_mount(self):
        if isinstance(self.child, Screen):
            self.push_screen(self.child, self.results.append)


@pytest.fixture
def tasks():
    return {
        "emotion": Summary(
            title="Emotion recognition",
            answers=Choice(("neutral", "happy")),
            question="Which emotion?",
            request={"question_id": "emotion"},
            examples=EXAMPLES,
        ),
        "sarcasm": Summary(
            title="Sarcasm detection",
            answers=YesOrNo(),
            question="Is it sarcastic?",
            request={"question_id": "sarcasm"},
            examples=EXAMPLES[:1],
        ),
        "intelligibility": Summary(
            title="Intelligibility",
            answers=Score(("Poor", "Fair", "Good"), 1, 3),
            question="How clear?",
            request={"question_id": "intelligibility"},
        ),
    }


@pytest.fixture
def store(tmp_path):
    return questions.Store(tmp_path / "data" / "questions.json")


@pytest.fixture
def session():
    return FakeSession()


@pytest.fixture
def microphones():
    return FakeMicrophones()


@pytest.fixture
def speaker():
    return FakeSpeaker()


@pytest.fixture
def main_screen(tasks, session, microphones, store, speaker):
    """A MainScreen factory on the fakes, on `task` with `saved` questions."""

    def screen(task="emotion", saved=None):
        if saved:
            store.save(saved)
        return MainScreen(
            tasks=questions.offered(saved, tasks) if saved else tasks,
            task=task,
            session=session,
            devices=DEVICES,
            device=None,
            open_microphone=microphones,
            key_repeat=KeyRepeat(),
            store=store,
            speaker=speaker,
        )

    return screen


@pytest.fixture
def playground(main_screen):
    """A PlaygroundApp factory on the fakes."""
    return lambda task="emotion", saved=None: PlaygroundApp(main_screen(task, saved))


@pytest.fixture
def loaded(until):
    """Wait until the main screen has loaded the model."""

    def started(screen):
        return isinstance(screen, MainScreen) and screen.loaded

    async def wait(pilot):
        await until(pilot, lambda: any(map(started, pilot.app.screen_stack)))

    return wait


@pytest.fixture
def settle():
    """Wait out a few microphone chunks, so the meter shows where it rests."""
    return lambda pilot: pilot.pause(4 * CHUNK_S)


@pytest.fixture
def clock(monkeypatch):
    """A settable clock for the recording timer, without touching the event loop's."""
    now = [0.0]
    monkeypatch.setattr(recording_timer, "time", SimpleNamespace(monotonic=lambda: now[0]))
    return now


@pytest.fixture
def host():
    return Host


@pytest.fixture
def verdict():
    return VERDICT


@pytest.fixture
def speech():
    return SPEECH


@pytest.fixture
def tap(until):
    """Tap Space once earlier presses are over and wait until it counts as a tap."""

    async def press(pilot, screen):
        await pilot.pause(tap_window(screen.push_to_talk.repeat))
        await pilot.press("space")
        await until(pilot, lambda: screen.talk_state is not TalkState.DECIDING)

    return press


@pytest.fixture
def held():
    """The press and the repeats of a key held from `start` for `seconds`."""

    def times(start, seconds, repeat):
        return [
            start,
            *takewhile(lambda t: t < start + seconds, count(start + repeat.delay, repeat.interval)),
        ]

    return times


@pytest.fixture
def hold(held):
    """Hold Space for `seconds`, sending the repeats the terminal would at their own times."""

    async def press(pilot, screen, seconds):
        for t in held(time.monotonic(), seconds, screen.push_to_talk.repeat):
            key = events.Key("space", " ")
            key.time = t
            pilot.app.post_message(key)
        await pilot.pause()

    return press


def _render(renderable, color_system):
    """What `renderable` prints 60 columns wide with `color_system`."""
    console = Console(file=io.StringIO(), width=60, color_system=color_system)
    with console.capture() as capture:
        console.print(renderable)
    return capture.get()


@pytest.fixture
def truecolor():
    """Render like Textual's own tests, so a colour shows up as its 24-bit code."""
    return partial(_render, color_system="truecolor")


@pytest.fixture
def plain():
    """Render without colour, so only the text is left."""
    return partial(_render, color_system=None)


def code(color):
    """The 24-bit foreground code of a theme colour such as `#0178D4`."""
    r, g, b = Color.parse(color).rgb
    return f"38;2;{r};{g};{b}"


@pytest.fixture
def foreground():
    return code


@pytest.fixture
def turns():
    """The rows of a turn history without their times."""
    return lambda history: [
        [cell.plain for cell in history.get_row_at(i)[1:]] for i in range(history.row_count)
    ]
