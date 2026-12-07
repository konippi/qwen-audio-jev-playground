"""What the playground and the inference container agree on."""

from pathlib import PurePosixPath

WEIGHTS_DIR = PurePosixPath("/weights")  # Where the weights appear in the container
EXAMPLES_DIR = PurePosixPath("/examples")  # Where the example clips appear in the container
INPUTS_DIR = PurePosixPath("/input")  # Where a session's recordings appear in the container
QUESTION_KEY = "request"  # The key of the SDK request in what the playground asks
AUDIO_KEY = "audio"  # The key of a recording's path in the container
CLIP_KEY = "clip"  # The key of an example clip's path under the examples
