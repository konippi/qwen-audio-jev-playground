import pytest

from qwen_audio_jev_playground import config, container
from qwen_audio_jev_playground.session import InferenceSession


@pytest.fixture(scope="session", autouse=True)
def catalog():
    """Use the downloaded catalog and clips, as the playground does."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(config, "EXAMPLES_DIR", config.CACHE_DIR / "examples")
        yield


@pytest.fixture(scope="module")
def session(model):
    """One running container per module, since loading the model is the slow part."""
    with InferenceSession(container.Limits()) as running:
        running.start()
        yield running
