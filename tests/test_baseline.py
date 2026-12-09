"""The baseline: proof that a refactor leaves every built asset as it was (pl-8xw.1)."""

import json

import pytest

from persian_light import baseline, cli


def write_build(root, files=None, built_at="2026-01-01", assets=None):
    """A small stand-in for a build: the files, and a manifest listing them."""
    files = {"w/a.png": b"a", "w/b.glb": b"b"} if files is None else files
    for rel, data in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data)
    if assets is None:
        assets = [{"id": rel, "kind": "x", "world": "w", "path": rel} for rel in files]
    manifest = {"built_at": built_at, "worlds": ["w"], "assets": assets}
    (root / "manifest.json").write_text(json.dumps(manifest))
    return root


def test_builds_differing_only_in_time_are_equal(tmp_path):
    a = baseline.fingerprint(write_build(tmp_path / "a", built_at="2026-01-01"))
    b = baseline.fingerprint(write_build(tmp_path / "b", built_at="2027-12-31"))
    assert baseline.compare(a, b) == []


def test_a_changed_file_is_named(tmp_path):
    a = baseline.fingerprint(write_build(tmp_path / "a"))
    b = baseline.fingerprint(write_build(tmp_path / "b", {"w/a.png": b"a", "w/b.glb": b"B"}))
    assert baseline.compare(a, b) == ["changed: w/b.glb"]


def test_a_changed_manifest_entry_is_named(tmp_path):
    entry = {"id": "lamp", "kind": "mesh", "world": "w", "path": "w/a.png"}
    files = {"w/a.png": b"a"}
    a = write_build(tmp_path / "a", files, assets=[{**entry, "params": {"n": 8}}])
    b = write_build(tmp_path / "b", files, assets=[{**entry, "params": {"n": 10}}])
    changes = baseline.compare(baseline.fingerprint(a), baseline.fingerprint(b))
    assert changes == ["changed: manifest.json#w/mesh/lamp"]


def test_the_manifests_order_counts(tmp_path):
    """A world's first layout is its default space."""
    assets = [{"id": i, "kind": "layout", "world": "w", "path": "w/a.png"} for i in ("p", "q")]
    files = {"w/a.png": b"a"}
    a = write_build(tmp_path / "a", files, assets=assets)
    b = write_build(tmp_path / "b", files, assets=assets[::-1])
    changes = baseline.compare(baseline.fingerprint(a), baseline.fingerprint(b))
    assert changes == ["changed: manifest.json"]


def test_added_removed_and_moved_files_are_told_apart():
    old = {"w/sky/stars.bin": "1", "w/gone.png": "2", "w/same.png": "3"}
    new = {"sky/stars.bin": "1", "w/new.png": "4", "w/same.png": "3"}
    assert baseline.compare(old, new) == [
        "added: w/new.png",
        "moved: w/sky/stars.bin -> sky/stars.bin",
        "removed: w/gone.png",
    ]


def test_one_copy_of_two_identical_files_going_is_a_removal():
    assert baseline.compare({"a": "1", "b": "1"}, {"a": "1"}) == ["removed: b"]


@pytest.fixture
def fake_build(monkeypatch):
    """Stand in for the 90-second build; the returned dict is what it 'makes'."""
    files = {"w/a.png": b"a"}

    def build(out_dir):
        return write_build(out_dir, files) / "manifest.json"

    monkeypatch.setattr(cli, "build_assets", build)
    return files


def test_the_command_records_then_checks(tmp_path, fake_build, capsys):
    file = tmp_path / "baseline.json"
    assert cli.main(["baseline", "--update", "--file", str(file)]) == 0
    assert cli.main(["baseline", "--file", str(file)]) == 0
    fake_build["w/a.png"] = b"different"
    capsys.readouterr()
    assert cli.main(["baseline", "--file", str(file)]) == 1
    assert "changed: w/a.png" in capsys.readouterr().out


def test_checking_without_a_baseline_says_how_to_make_one(tmp_path, fake_build, capsys):
    assert cli.main(["baseline", "--file", str(tmp_path / "none.json")]) == 1
    assert "--update" in capsys.readouterr().out
