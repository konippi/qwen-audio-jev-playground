"""The task list, with your own questions, beside where the opened task is tried."""

import time
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from typing import ClassVar

from textual import events, on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.reactive import var
from textual.screen import Screen
from textual.timer import Timer
from textual.widgets import Footer, HelpPanel
from textual.worker import get_current_worker

from qwen_audio_jev_playground import answers, pcm, questions, tasks
from qwen_audio_jev_playground.keyboard import KeyRepeat
from qwen_audio_jev_playground.tasks import Request, Summary
from qwen_audio_jev_playground.tui import state, workers
from qwen_audio_jev_playground.tui.actions import KEYS, Action
from qwen_audio_jev_playground.tui.messages import (
    Answered,
    Failed,
    Heard,
    LoadFailed,
    MicrophoneFailed,
    PlayFailed,
    Ready,
)
from qwen_audio_jev_playground.tui.protocols import Microphone, OpenMicrophone, Session, Speaker
from qwen_audio_jev_playground.tui.push_to_talk import Effect, PushToTalk, TalkState
from qwen_audio_jev_playground.tui.screens.microphone_picker import Chosen, MicrophonePicker
from qwen_audio_jev_playground.tui.screens.question_form import (
    Deleted,
    Outcome,
    QuestionForm,
    Saved,
)
from qwen_audio_jev_playground.tui.screens.turn_detail import TurnDetail
from qwen_audio_jev_playground.tui.state import Phase, Recording, Situation
from qwen_audio_jev_playground.tui.turns import Answer, Ask, Failure, Turn
from qwen_audio_jev_playground.tui.widgets import (
    InputList,
    LevelMeter,
    QuestionPanel,
    TaskList,
    TaskPicker,
    TryPane,
    TurnHistory,
    VoiceRow,
)

CAPTURE_GROUP = "capture"  # The worker reading the microphone, which a new one replaces
PLAY_GROUP = "play"  # The worker starting a clip, which a new one replaces
TALK_KEY = KEYS[Action.TALK]  # Held to talk, or tapped to start and stop


class MainScreen(Screen[None]):
    """Hold the phase and route keys, worker results and task changes to the panes."""

    AUTO_FOCUS = "TaskList"
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding(KEYS[Action.TALK], Action.TALK, "Talk"),
        Binding(KEYS[Action.CANCEL], Action.CANCEL, "Cancel"),
        Binding(KEYS[Action.HOME], Action.HOME, "Back to tasks", show=False),
        Binding(KEYS[Action.PICK_MICROPHONE], Action.PICK_MICROPHONE, "Microphone"),
        Binding(KEYS[Action.HISTORY], Action.HISTORY, "History", show=False),
        Binding(KEYS[Action.NEW_QUESTION], Action.NEW_QUESTION, "New question"),
        Binding(KEYS[Action.EDIT_QUESTION], Action.EDIT_QUESTION, "Edit question"),
        Binding(KEYS[Action.SEARCH], Action.SEARCH, "Search"),
        Binding(KEYS[Action.HELP], Action.HELP, "Help"),
    ]

    offered: var[dict[str, Summary]] = var(dict, init=False, bindings=True)
    selected: var[str] = var("", init=False, bindings=True)
    example: var[int | None] = var(None, init=False, bindings=True)
    phase: var[Phase] = var(Phase.IDLE, init=False, bindings=True)
    loaded: var[bool] = var(False, init=False, bindings=True)
    pending: var[Recording | None] = var(None, init=False, bindings=True)
    hearing: var[bool] = var(True, init=False, bindings=True)
    talk_state: var[TalkState] = var(TalkState.IDLE, init=False)
    device: var[str | None] = var(None, init=False)
    turns: var[tuple[Turn, ...]] = var((), init=False, bindings=True)

    def __init__(
        self,
        *,
        tasks: Mapping[str, Summary],
        task: str,
        session: Session,
        devices: Sequence[str],
        device: str | None,
        open_microphone: OpenMicrophone,
        key_repeat: KeyRepeat,
        store: questions.Store,
        speaker: Speaker,
    ) -> None:
        """Offer `tasks` and `devices`, keeping the questions you write in `store`."""
        super().__init__()
        self.push_to_talk = PushToTalk(key_repeat)
        self.set_reactive(MainScreen.offered, dict(tasks))
        self.set_reactive(MainScreen.selected, task)
        self.set_reactive(MainScreen.device, device)
        self.store = store
        self.session = session
        self.devices = devices
        self.open_microphone = open_microphone
        self.speaker = speaker
        self._microphone: Microphone | None = None
        self._awaited = Ask(task)
        self._asked = tasks[task]
        self._settling: Timer | None = None

    def compose(self) -> ComposeResult:
        """Tasks on the left, and where to try the selected one on the right."""
        with Horizontal():
            yield TaskPicker(state.groups(self.offered), self.selected, state.GROUP_HINTS)
            yield TryPane().data_bind(MainScreen.device, MainScreen.turns, MainScreen.loaded)
        yield Footer()

    def on_mount(self) -> None:
        """Start the session and the microphone."""
        self._show_selected()
        self._show_state()
        self._run(partial(workers.start, self.session))
        self._use_microphone(self.device)

    def on_unmount(self) -> None:
        """Stop the microphone so its worker ends, and the speakers."""
        if self._microphone is not None:
            self._microphone.close()
        self.speaker.stop()

    def watch_phase(self) -> None:
        """Lock the tasks while busy, and show the phase."""
        busy = self.phase in state.BUSY_PHASES
        self.query_one(TaskPicker).disabled = busy
        if not busy and self.focused is None:
            self.action_home()
        self.query_one(TryPane).recording = self.phase is Phase.RECORDING
        self._show_state()

    def watch_selected(self) -> None:
        """Offer the newly selected task."""
        self._show_selected()

    def watch_example(self) -> None:
        """Show what the highlighted input will be asked."""
        question = tasks.asked(self.offered[self.selected], self.example)
        self.query_one(QuestionPanel).show(question)

    def watch_pending(self) -> None:
        """Show what to do with the recording that waits."""
        self._show_state()

    def watch_hearing(self) -> None:
        """Show whether your voice can be heard."""
        self._show_state()

    def watch_talk_state(self) -> None:
        """Show how the talk key is being pressed."""
        self._show_state()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """Grey out or hide what is not allowed now."""
        if action not in Action:
            return True
        return state.shown(Action(action), self._situation)

    def on_key(self, event: events.Key) -> None:
        """Time every Space, repeats included, that the search box does not take."""
        if event.key == TALK_KEY:
            event.stop()
            self._follow(self.push_to_talk.press(event.time, can_start=self._can_start))

    def action_talk(self) -> None:
        """Start a recording from the footer, or send the one in progress."""
        self._follow(self.push_to_talk.tap(time.monotonic(), can_start=self._can_start))

    def action_cancel(self) -> None:
        """Drop the recording, whether it is still going or waits for the model."""
        self.pending = None
        if self.phase is Phase.RECORDING:
            self.push_to_talk.cancel()
            self._follow(None)
            self.microphone.stop()
            self.phase = Phase.IDLE

    def action_home(self) -> None:
        """Go back to the task list."""
        self.query_one(TaskList).focus()

    def action_history(self) -> None:
        """Browse the turns so far."""
        self.query_one(TurnHistory).focus()

    def action_pick_microphone(self) -> None:
        """Choose another microphone."""
        self.app.push_screen(MicrophonePicker(self.devices, self.device), self._picked)

    def action_help(self) -> None:
        """Show or hide every key that works here."""
        if self.query(HelpPanel):
            self.app.action_hide_help_panel()
        else:
            self.app.action_show_help_panel()

    def action_search(self) -> None:
        """Put the cursor in the task search box."""
        self.query_one(TaskPicker).focus_search()

    def action_run(self) -> None:
        """Ask the model about the highlighted example, or record your voice."""
        if self.example is None:
            self.action_talk()
            return
        ask = Ask(self.selected, self.example)
        self._await(ask)
        self.phase = Phase.ANSWERING
        self._asked = self.offered[ask.task]
        labelled = self._asked.examples[self.example]
        self._run(partial(workers.answer_example, self.session, ask, labelled))

    def action_listen(self) -> None:
        """Play the highlighted example."""
        if self.example is None:
            return
        clip = self.offered[self.selected].examples[self.example].clip
        self._run(partial(workers.play, self.speaker, tasks.clip(clip)), only=PLAY_GROUP)

    def action_new_question(self) -> None:
        """Write a question of your own."""
        name = questions.next_name(self.offered)
        self.app.push_screen(QuestionForm(), partial(self._written, name))

    def action_edit_question(self) -> None:
        """Change or delete the selected question of your own."""
        name = self.selected
        form = QuestionForm(self.offered[name].request)
        self.app.push_screen(form, partial(self._written, name))

    @on(TaskList.Changed)
    def _choose(self, event: TaskList.Changed) -> None:
        """Try the highlighted task from now on."""
        self.selected = event.task

    @on(TaskList.Opened)
    def _open(self) -> None:
        """Move to the inputs of the opened task."""
        self.query_one(VoiceRow).focus()

    @on(InputList.Pointed)
    def _point(self, event: InputList.Pointed) -> None:
        """Run the highlighted input from now on."""
        self.example = event.example

    @on(InputList.Clicked)
    async def _click(self, event: InputList.Clicked) -> None:
        """Run the clicked input, which the cursor may not have reached yet."""
        self.example = event.example
        await self.run_action(Action.RUN)

    @on(Ready)
    def _loaded(self) -> None:
        """Answer the recording that waited for the model."""
        self.loaded = True
        if self.pending is not None:
            self._answer(self.pending)

    @on(LoadFailed)
    def _not_loaded(self, event: LoadFailed) -> None:
        """Quit with the reason the model could not be loaded."""
        self.app.exit(event.error)

    @on(Heard)
    def _heard(self, event: Heard) -> None:
        """Move the level meter while recording, unless the app is closing and it is gone."""
        if self.phase is not Phase.RECORDING:
            return
        for meter in self.query(LevelMeter):
            meter.add(event.level)

    @on(MicrophoneFailed)
    def _deaf(self, event: MicrophoneFailed) -> None:
        """Say why the microphone stopped and disable recording until another is chosen."""
        if self.phase is Phase.RECORDING:
            self.action_cancel()
        self.hearing = False
        self.notify(str(event.error), severity="error", markup=False)

    @on(PlayFailed)
    def _unplayed(self, event: PlayFailed) -> None:
        """Say why the clip did not play."""
        self.notify(str(event.error), severity="error", markup=False)

    @on(Answered)
    def _answered(self, event: Answered) -> None:
        """List the verdict, judged against the label when it is on an example clip."""
        ask = event.ask
        judgement = None
        if ask.example is not None:
            target = self._asked.examples[ask.example].target
            judgement = answers.judge(target, event.verdict)
        self._list_turn(ask, Answer(event.verdict, judgement))
        self.phase = Phase.IDLE

    @on(Failed)
    def _failed(self, event: Failed) -> None:
        """List the error and carry on."""
        self._list_turn(event.ask, Failure(str(event.error)))
        self.phase = Phase.IDLE

    @on(TurnHistory.Opened)
    def _read(self, event: TurnHistory.Opened) -> None:
        """Show the chosen turn in full."""
        self.app.push_screen(TurnDetail(event.turn))

    def release(self, key: str, t: float) -> None:
        """End a hold or lock a tap when the talk key comes up at `t`."""
        if key == TALK_KEY:
            self._follow(self.push_to_talk.release(t))

    @property
    def _can_start(self) -> bool:
        return self.phase is Phase.IDLE and state.allowed(Action.TALK, self._situation)

    def _tick(self) -> None:
        """Notice a tap or a release that the talk key did not report."""
        self._follow(self.push_to_talk.tick(time.monotonic()))

    def _follow(self, effect: Effect | None) -> None:
        """Show how the talk key is held, then start or send the recording as it decides."""
        self.talk_state = self.push_to_talk.state
        self._settle()
        match effect:
            case Effect.START:
                self._start_recording()
            case Effect.SEND:
                self._send(self.microphone.stop())

    def _settle(self) -> None:
        """Tick once the repeat that the talk key is waiting for would be overdue."""
        if self._settling is not None:
            self._settling.stop()
            self._settling = None
        if (due := self.push_to_talk.due) is None:
            return
        if (wait := due - time.monotonic()) > 0:
            self._settling = self.set_timer(wait, self._tick)
        else:
            self.call_later(self._tick)

    def _start_recording(self) -> None:
        """Record your voice for the selected task, dropping what waited or played."""
        self.pending = None
        self.speaker.stop()
        if self.example is not None:
            self.query_one(VoiceRow).focus()
        self._await(Ask(self.selected))
        self.microphone.record()
        self.phase = Phase.RECORDING

    def _send(self, taken: bytes) -> None:
        """Ask the model about `taken`, or keep it until the model is loaded, if it is heard."""
        self.phase = Phase.IDLE
        if not pcm.is_heard(taken):
            self.notify(
                "The recording was too short or too quiet, so it was not sent.", severity="warning"
            )
        elif self.loaded:
            self._answer(Recording(self.selected, taken))
        else:
            self.pending = Recording(self.selected, taken)

    def _answer(self, recording: Recording) -> None:
        """Ask the model about `recording`."""
        self.pending = None
        self.phase = Phase.ANSWERING
        ask = Ask(recording.task)
        self._asked = self.offered[ask.task]
        self._run(partial(workers.answer, self.session, ask, self._asked.request, recording.pcm))

    def _await(self, ask: Ask) -> None:
        """Clear the answer and wait for the one to `ask`."""
        self._awaited = ask
        self.query_one(TryPane).answer = None

    def _list_turn(self, ask: Ask, outcome: Answer | Failure) -> None:
        """List the turn that `ask` ended in `outcome`, showing it where that is still awaited."""
        turn = Turn(ask, tasks.asked(self._asked, ask.example), outcome)
        self.turns = (turn, *self.turns)
        if ask == self._awaited:
            self.query_one(TryPane).answer = turn

    def _written(self, name: str, outcome: Outcome) -> None:
        """Keep or delete the question `name` as the form decided."""
        match outcome:
            case Saved(request):
                self._offer(questions.kept(self.offered, name, request), name)
            case Deleted():
                remaining = questions.dropped(self.offered, name)
                self._offer(remaining, next(iter(remaining)))

    def _offer(self, offered: dict[str, Summary], selected: str) -> None:
        """List the `offered` tasks with `selected` shown afresh, once your questions are saved."""
        self._save(questions.requests(offered))
        self.offered = offered
        self.query_one(TaskPicker).regroup(state.groups(offered), selected)
        if selected == self.selected:
            self._show_selected()
        self.selected = selected
        if self.pending is not None and self.pending.task not in offered:
            self.pending = None

    def _save(self, saved: Mapping[str, Request]) -> None:
        """Save your questions, saying why when that fails."""
        try:
            self.store.save(saved)
        except OSError as exc:
            self.notify(f"Could not save {self.store.path}: {exc}", severity="error", markup=False)

    @property
    def microphone(self) -> Microphone:
        """The microphone in use."""
        if self._microphone is None:
            raise RuntimeError("the screen is not mounted")
        return self._microphone

    def _picked(self, chosen: Chosen | None) -> None:
        """Listen to the chosen microphone, unless it is the one in use and still heard."""
        if chosen is not None and (chosen.device != self.device or not self.hearing):
            self._use_microphone(chosen.device)

    def _use_microphone(self, device: str | None) -> None:
        """Close the current microphone, open `device` and report its levels."""
        if self._microphone is not None:
            self._microphone.close()
        self._microphone = self.open_microphone(device)
        self.device = device
        self.hearing = True
        self._run(partial(workers.capture, self._microphone, _cancelled), only=CAPTURE_GROUP)

    @property
    def _situation(self) -> Situation:
        return Situation(
            phase=self.phase,
            own=self.offered[self.selected].own,
            loaded=self.loaded,
            hearing=self.hearing,
            pending=self.pending is not None,
            example=self.example,
            answered=bool(self.turns),
        )

    def _show_selected(self) -> None:
        """Offer the selected task with your voice highlighted and no answer yet."""
        self.query_one(TryPane).show_task(self.selected, self.offered[self.selected])
        self._await(Ask(self.selected))
        self.example = None

    def _show_state(self) -> None:
        """Show the next step for your voice, and whether an answer is on its way."""
        now = self._situation
        pane = self.query_one(TryPane)
        pane.hint = state.hint(now, self.talk_state)
        pane.progress = state.progress(now)

    def _run(self, job: Callable[[workers.Post], None], *, only: str | None = None) -> None:
        """Run `job` in a thread tied to this screen, as the `only` one of its kind."""
        work = partial(job, self.post_message)
        self.run_worker(work, thread=True, group=only or "default", exclusive=only is not None)


def _cancelled() -> bool:
    """Whether the worker running this was cancelled."""
    return get_current_worker().is_cancelled
