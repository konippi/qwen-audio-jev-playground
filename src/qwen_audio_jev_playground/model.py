"""CPU inference with the SDK."""

from pathlib import Path
from typing import Any

lazy import torch
lazy from qwen_audio_jev import JevForAudioDecision, JevProcessor
lazy from qwen_audio_jev.hf.streaming_jev import probabilities_for
lazy from qwen_audio_jev.protocol import bundle_for, response_for


class Model:
    """Jev-Tiny on CPU."""

    def __init__(self, directory: Path) -> None:
        """Load the processor and weights from `directory` only."""
        self._processor = JevProcessor.from_pretrained(directory)
        self._network = JevForAudioDecision.from_pretrained(
            directory,
            dtype=torch.float32,
            device_map={"": "cpu"},
            local_files_only=True,
            attn_implementation="sdpa",
        )

    def respond(self, request: dict[str, Any]) -> dict[str, Any]:
        """The SDK response for a normalized request about one recording."""
        with torch.inference_mode():
            output = self._network(**self._processor(request))
        criteria_count = len(request["criteria"])
        probabilities = probabilities_for(output, request["task"], criteria_count, streaming=False)
        return response_for(bundle_for(request), probabilities)
