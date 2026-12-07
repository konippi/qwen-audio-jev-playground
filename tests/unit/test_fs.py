import pytest

from qwen_audio_jev_playground.fs import inside, tree_digest, write_text_atomic


def test_write_text_atomic_creates_folders_and_leaves_no_temporary_file(tmp_path):
    path = tmp_path / "a" / "b" / "file.txt"
    write_text_atomic(path, "old")
    write_text_atomic(path, "new")
    assert path.read_text() == "new"
    assert list(path.parent.iterdir()) == [path]


def test_tree_digest_follows_content_and_relative_paths_only(tmp_path):
    for root in ("one", "two"):
        (tmp_path / root).mkdir()
        (tmp_path / root / "a.txt").write_text("a")

    def digest(root):
        return tree_digest((tmp_path / root).iterdir(), tmp_path / root)

    before = digest("one")
    assert digest("two") == before
    (tmp_path / "two" / "a.txt").write_text("changed")
    assert digest("two") != before
    (tmp_path / "one" / "a.txt").rename(tmp_path / "one" / "b.txt")
    assert digest("one") != before


@pytest.mark.parametrize("path", ["../outside", "/etc/hosts"])
def test_a_path_that_leaves_the_root_is_refused(tmp_path, path):
    with pytest.raises(ValueError, match="leaves"):
        inside(tmp_path, path)


def test_a_path_that_stays_inside_the_root_is_the_file_there(tmp_path):
    assert inside(tmp_path, "audios/../a.wav") == tmp_path.resolve() / "a.wav"
