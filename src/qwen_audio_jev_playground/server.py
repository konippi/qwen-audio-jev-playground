"""The model answering questions in the inference container."""

import logging
import os
from pathlib import Path
from typing import Any

lazy from qwen_audio_jev.protocol import normalize_request
lazy from transformers.utils import logging as hf_logging

from qwen_audio_jev_playground import contract, fs, log, protocol
from qwen_audio_jev_playground.model import Model

logger = logging.getLogger(__name__)


def main() -> None:
    """Answer recordings and example clips from stdin with the model loaded once."""
    log.configure(log.Level(os.environ.get(log.LEVEL_ENV_VAR, log.Level.INFO)))
    protocol.serve(_load)


def _load() -> protocol.Handler:
    """Load the model and return what answers a request with it."""
    _quiet_transformers()
    model = Model(Path(contract.WEIGHTS_DIR))

    def handle(request: dict[str, Any]) -> dict[str, Any]:
        """The SDK's answer to a question about a recording or an example clip."""
        match request:
            case {contract.QUESTION_KEY: dict(question), contract.AUDIO_KEY: str(path)}:
                audio = Path(path)
            case {contract.QUESTION_KEY: dict(question), contract.CLIP_KEY: str(path)}:
                audio = fs.inside(Path(contract.EXAMPLES_DIR), path)
            case _:
                raise ValueError(f"unknown request {request!r}")
        response = model.respond(normalize_request({**question, "audio": [str(audio)]}))
        return next(iter(response["answers"].values()))

    return handle


def _quiet_transformers() -> None:
    """Silence transformers unless debugging, when it reports its progress."""
    if logger.isEnabledFor(logging.DEBUG):
        hf_logging.set_verbosity_info()
    else:
        hf_logging.set_verbosity_error()
        hf_logging.disable_progress_bar()


if __name__ == "__main__":
    main()
