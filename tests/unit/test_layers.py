import sys
from pathlib import Path

import qwen_audio_jev_playground

PACKAGE = Path(qwen_audio_jev_playground.__file__).parent
CONTAINER_SIDE = {"model", "server"}  # The only modules that run the SDK, and only in the container
SHARED = {"contract", "exceptions", "fs", "log", "protocol"}  # What both sides of it read
SDK_AND_RUNTIME = {"qwen_audio_jev", "torch", "transformers"}


def test_only_the_container_side_runs_the_sdk(imports):
    for path in PACKAGE.rglob("*.py"):
        used = {module.split(".")[0] for module in imports(path)} & SDK_AND_RUNTIME
        assert not used or path.stem in CONTAINER_SIDE, f"{path.name} imports {used}"


def test_the_playground_never_imports_the_container_side(imports):
    inside = {f"{PACKAGE.name}.{name}" for name in CONTAINER_SIDE}
    for path in PACKAGE.rglob("*.py"):
        if path.stem not in CONTAINER_SIDE:
            assert not inside & set(imports(path)), f"{path.name} imports the container side"


def test_the_container_side_imports_only_what_both_sides_share(imports):
    for name in CONTAINER_SIDE | SHARED:
        for module in imports(PACKAGE / f"{name}.py"):
            if module.startswith(f"{PACKAGE.name}."):
                assert module.split(".")[1] in CONTAINER_SIDE | SHARED, f"{name} imports {module}"


def test_the_container_side_needs_nothing_the_image_leaves_out(imports):
    installed = sys.stdlib_module_names | SDK_AND_RUNTIME | {PACKAGE.name}
    for name in CONTAINER_SIDE | SHARED | {"__init__"}:
        used = {module.split(".")[0] for module in imports(PACKAGE / f"{name}.py")}
        assert used <= installed, f"{name} imports {used - installed}"


def test_only_the_command_line_reaches_the_interface(imports):
    interface = (f"{PACKAGE.name}.tui", "textual", "rich")
    for path in PACKAGE.glob("*.py"):
        used = {module for module in imports(path) if module.startswith(interface)}
        assert not used or path.stem == "cli", f"{path.name} imports {used}"
