from pathlib import Path

import pytest

from qwen_audio_jev_playground import tui

TUI = Path(tui.__file__).parent
PACKAGE = tui.__name__


UI = {"screens", "app", "widgets", "messages", "state", "workers"}
TEXTUAL_FREE = ("protocols", "actions", "hints", "text", "metering", "turns", "push_to_talk")
LAYERS = {
    "widgets": {"screens", "app", "protocols", "messages", "state", "workers"},
    "workers.py": {"screens", "app", "widgets", "textual"},
    "state.py": {"screens", "app", "widgets", "messages", "workers", "textual"},
    "messages.py": {"screens", "app", "widgets", "workers"},
    "screens": {"app"},
    "key_release.py": UI,
    **{f"{name}.py": UI | {"textual"} for name in TEXTUAL_FREE},
}


@pytest.mark.parametrize(("layer", "forbidden"), LAYERS.items(), ids=[Path(n).stem for n in LAYERS])
def test_dependencies_point_inwards(imports, layer, forbidden):
    paths = sorted((TUI / layer).rglob("*.py")) if (TUI / layer).is_dir() else [TUI / layer]
    for path in paths:
        for module in imports(path):
            name = module.removeprefix(f"{PACKAGE}.").split(".")[0]
            assert name not in forbidden, f"{path.relative_to(TUI)} imports {module}"
