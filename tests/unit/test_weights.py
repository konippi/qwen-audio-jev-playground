import hashlib
import json

import pytest

from qwen_audio_jev_playground import config, weights
from qwen_audio_jev_playground.config import model_source
from qwen_audio_jev_playground.exceptions import PlaygroundError
from qwen_audio_jev_playground.weights import verify


def _export(directory, *, status="PASS", file="config.json", size=2):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "config.json").write_text("{}")
    (directory / weights.HUB_DIR).mkdir(exist_ok=True)
    (directory / weights.HUB_DIR / "state").touch()
    entry = {"file": file, "bytes": size, "sha256": hashlib.sha256(b"{}").hexdigest()}
    code = {"file": "modeling.py", "bytes": 1, "sha256": "0" * 64}
    manifest = {"status": status, "format": "huggingface_qwen_audio_jev_v1", "files": [entry, code]}
    (directory / weights.MANIFEST_FILE).write_text(json.dumps(manifest))


def test_verify_checks_every_listed_file(tmp_path):
    _export(tmp_path)
    verify(tmp_path)
    (tmp_path / "config.json").write_text("[]")
    with pytest.raises(PlaygroundError, match=r"config\.json"):
        verify(tmp_path)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"status": "FAIL"}, "invalid at status"),
        ({"size": "2"}, "invalid at files.0.bytes"),
        ({"file": "../config.json"}, "integrity"),
        ({"file": "missing.json"}, "integrity"),
    ],
    ids=["failed-status", "bad-size", "path-escape", "missing-file"],
)
def test_verify_rejects_an_untrustworthy_manifest(tmp_path, change, reason):
    _export(tmp_path / "model", **change)
    (tmp_path / "config.json").write_text("{}")
    with pytest.raises(PlaygroundError, match=reason):
        verify(tmp_path / "model")


def test_verify_rejects_a_missing_manifest(tmp_path):
    with pytest.raises(PlaygroundError, match="missing or unreadable"):
        verify(tmp_path)


@pytest.fixture
def fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path)


@pytest.mark.usefixtures("fresh")
def test_ensure_reports_a_failed_download(monkeypatch):
    def offline(*args, **kwargs):
        raise ConnectionError("Network is unreachable\nmore detail")

    monkeypatch.setattr(weights, "snapshot_download", offline)
    with pytest.raises(PlaygroundError, match=r"Network is unreachable$"):
        weights.ensure()


@pytest.mark.usefixtures("fresh")
def test_ensure_rejects_a_file_the_manifest_does_not_vouch_for(monkeypatch):
    def with_code(*args, local_dir, **kwargs):
        (local_dir / "sub").mkdir(parents=True)
        (local_dir / "sub" / "modeling.py").touch()
        _export(local_dir)

    monkeypatch.setattr(weights, "snapshot_download", with_code)
    with pytest.raises(PlaygroundError, match=r"sub/modeling\.py is not in the manifest"):
        weights.ensure()


@pytest.mark.usefixtures("fresh")
def test_ensure_downloads_and_verifies_only_once(monkeypatch):
    calls = []

    def download(repo_id, *, revision, allow_patterns, local_dir):
        calls.append((repo_id, revision, allow_patterns))
        _export(local_dir)

    monkeypatch.setattr(weights, "snapshot_download", download)
    weights.ensure()
    weights.ensure()
    source = model_source()
    assert calls == [(source.repo_id, source.revision, list(source.allow_patterns))]
