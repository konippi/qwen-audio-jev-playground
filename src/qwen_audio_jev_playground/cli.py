"""Try Qwen-Audio-3.1-Jev-Tiny tasks on CPU."""

import logging
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from typing import Annotated

import typer

from qwen_audio_jev_playground import (
    container,
    examples,
    keyboard,
    log,
    microphone,
    questions,
    session,
    speaker,
    tasks,
    weights,
)
from qwen_audio_jev_playground.exceptions import PlaygroundError
lazy from qwen_audio_jev_playground.tui.app import PlaygroundApp
lazy from qwen_audio_jev_playground.tui.screens import MainScreen

app = typer.Typer(add_completion=False)

logger = logging.getLogger(__name__)


@contextmanager
def _error_handler() -> Generator[None]:
    """Report a PlaygroundError in one line and exit 1."""
    try:
        yield
    except PlaygroundError as exc:
        logger.debug("Traceback", exc_info=True)
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from None


def _require_offered(task: str, offered: Mapping[str, tasks.Summary]) -> None:
    """Report a task the playground does not offer as a usage error."""
    if task in offered:
        return
    if task in tasks.catalog():
        message = f"The task {task!r} needs a stream or several recordings, not one."
    else:
        message = f"{task!r} is not a known task. Choose from {', '.join(offered)}."
    raise typer.BadParameter(message, param_hint="--task")


@app.command(help=__doc__)
def main(
    log_level: Annotated[
        log.Level,
        typer.Option(envvar=log.LEVEL_ENV_VAR, help="How much progress to report on stderr."),
    ] = log.Level.INFO,
    task: Annotated[str, typer.Option(help="The task to select at start.")] = "emotion",
    device: Annotated[
        str | None,
        typer.Option(
            help="The microphone to start with, by name or index. The system's if left out."
        ),
    ] = None,
    cpus: Annotated[
        int | None,
        typer.Option(
            envvar="CPUS", min=1, help="The CPUs the model may use. Every one if left out."
        ),
    ] = None,
    memory: Annotated[
        str,
        typer.Option(envvar="MEMORY", help="The memory the model may use, as Docker spells it."),
    ] = container.DEFAULT_MEMORY,
) -> None:
    """Try tasks on your voice or their example clips with the model loaded once."""
    log.configure(log_level)
    limits = container.Limits(memory=memory) if cpus is None else container.Limits(cpus, memory)
    with _error_handler():
        microphone.require()
        container.require()
        examples.ensure()
        store = questions.Store()
        offered = questions.offered(store.load(), tasks.summaries())
        _require_offered(task, offered)
        devices = microphone.devices()
        name = microphone.resolve(device, devices)
        weights.ensure()
        with session.InferenceSession(limits) as running:
            main_screen = MainScreen(
                tasks=offered,
                task=task,
                session=running,
                devices=devices,
                device=name,
                open_microphone=microphone.Microphone,
                key_repeat=keyboard.read_key_repeat(),
                store=store,
                speaker=speaker.Speaker(),
            )
            error = PlaygroundApp(main_screen).run()
        if error is not None:
            raise error
