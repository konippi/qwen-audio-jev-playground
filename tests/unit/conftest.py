import ast

import pytest

from qwen_audio_jev_playground import container, examples, weights


@pytest.fixture(autouse=True)
def _isolated(monkeypatch):
    """Never touch Docker or the network, which the integration and e2e tests cover."""

    def refuse(*args, **kwargs):
        raise AssertionError("unit tests must not run Docker or download anything")

    monkeypatch.setattr(container, "_docker", refuse)
    monkeypatch.setattr(weights, "snapshot_download", refuse)
    monkeypatch.setattr(examples.urllib.request, "urlopen", refuse)


@pytest.fixture
def imports():
    """The modules a source file imports, lazily or not, apart from what mutation testing adds."""

    def modules(path):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module:
                yield node.module
                yield from (f"{node.module}.{alias.name}" for alias in node.names)
            elif isinstance(node, ast.Import):
                yield from (alias.name for alias in node.names)

    return lambda path: (module for module in modules(path) if not module.startswith("mutmut"))
