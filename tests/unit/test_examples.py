import contextlib
import io
import subprocess
import tarfile
import tempfile
from pathlib import Path
from unittest import mock

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from qwen_audio_jev_playground import config, examples, verification
from qwen_audio_jev_playground.exceptions import PlaygroundError

SDK = Path("third_party/qwen-audio-jev")
FILES = {
    "sdk-0/examples/tasks/catalog.json": b"{}",
    "sdk-0/examples/audios/a.wav": b"RIFF",
    "sdk-0/examples/task_demo.py": b"import os",
    "sdk-0/src/sdk.py": b"import os",
    "sdk-0/README.md": b"# SDK",
}


paths = st.builds(
    lambda top, folder, rest: "/".join([top, folder, *rest]),
    st.sampled_from(["sdk-0", "..", ""]),
    st.sampled_from(["examples", "src"]),
    st.lists(st.sampled_from(["..", ".", "", "audios", "a.wav", "b.json", "c.py"]), max_size=4),
)
kinds = st.sampled_from([tarfile.REGTYPE, tarfile.DIRTYPE, tarfile.SYMTYPE, tarfile.LNKTYPE])


def _archive(files, others=()):
    """A tarball of `files` by name, and of `others` by name, type and link target."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
        for name, kind, target in others:
            member = tarfile.TarInfo(name)
            member.type, member.linkname = kind, target
            archive.addfile(member)
    return buffer.getvalue()


@pytest.fixture
def served(tmp_path, monkeypatch):
    """A source whose archive holds FILES, and the URLs asked for."""
    asked = []
    monkeypatch.setattr(config, "EXAMPLES_DIR", tmp_path / "cache" / "examples")

    def urlopen(url, timeout):
        asked.append(url)
        return io.BytesIO(_archive(FILES))

    monkeypatch.setattr(examples.urllib.request, "urlopen", urlopen)
    return asked


def _pin(monkeypatch, sha256):
    source = config.ExampleSource(repository="owner/sdk", revision="0" * 40, sha256=sha256)
    monkeypatch.setattr(config, "example_source", lambda: source)


def test_ensure_replaces_what_is_there_with_the_data_of_the_examples_folder_only_once(
    served, tmp_path, monkeypatch
):
    expected = tmp_path / "expected"
    for name in ("tasks/catalog.json", "audios/a.wav"):
        (expected / name).parent.mkdir(parents=True, exist_ok=True)
        (expected / name).write_bytes(FILES[f"sdk-0/examples/{name}"])
    _pin(monkeypatch, examples.digest(expected))
    (config.EXAMPLES_DIR / "tasks").mkdir(parents=True)
    (config.EXAMPLES_DIR / "tasks" / "stale.json").write_text("{}")
    examples.ensure()
    examples.ensure()
    assert served == [f"https://github.com/owner/sdk/archive/{'0' * 40}.tar.gz"]
    kept = {p.relative_to(config.EXAMPLES_DIR).as_posix() for p in config.EXAMPLES_DIR.rglob("*.*")}
    assert kept == {"tasks/catalog.json", "audios/a.wav", verification.MARKER_FILE}
    assert list(config.EXAMPLES_DIR.parent.iterdir()) == [config.EXAMPLES_DIR]


@pytest.mark.usefixtures("served")
def test_ensure_rejects_content_that_is_not_the_pinned_one(monkeypatch):
    _pin(monkeypatch, "0" * 64)
    with pytest.raises(PlaygroundError, match="integrity check failed"):
        examples.ensure()
    assert not config.EXAMPLES_DIR.exists()


@pytest.mark.usefixtures("served")
def test_ensure_reports_a_failed_download(monkeypatch):
    def offline(url, timeout):
        raise ConnectionError("Network is unreachable")

    monkeypatch.setattr(examples.urllib.request, "urlopen", offline)
    with pytest.raises(PlaygroundError, match=r"Could not download .*Network is unreachable"):
        examples.ensure()


@example([("sdk-0/examples/../a.wav", tarfile.REGTYPE, "")])
@example([("sdk-0/examples/b.json", tarfile.SYMTYPE, "a.wav")])
@given(st.lists(st.tuples(paths, kinds, paths), max_size=6))
def test_whatever_an_archive_holds_only_data_files_land_and_only_in_the_folder(members):
    archive = io.BytesIO(_archive({}, members))
    with (
        tempfile.TemporaryDirectory() as scratch,
        mock.patch.object(examples.urllib.request, "urlopen", return_value=archive),
    ):
        folder = Path(scratch).resolve().joinpath(*"abcd", "examples")
        with contextlib.suppress(PlaygroundError):
            examples._download("https://example.invalid/sdk.tar.gz", folder)
        landed = [p for p in Path(scratch).resolve().rglob("*") if p.is_symlink() or p.is_file()]
        for path in landed:
            assert not path.is_symlink()
            assert path.is_relative_to(folder)
            assert path.suffix in examples.KEPT_SUFFIXES


@pytest.mark.usefixtures("sdk_checkout")
def test_the_pin_is_the_sdk_checkout():
    source = config.example_source()
    head = subprocess.check_output(["git", "-C", SDK, "rev-parse", "HEAD"], text=True).strip()
    assert (source.revision, source.sha256) == (head, examples.digest(SDK / "examples"))
