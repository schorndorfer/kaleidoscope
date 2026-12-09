import json

import pytest
from plain_world import PLAIN

from persian_light import __version__, cli
from persian_light.cli import main


def test_build_assets_writes_manifest(built_manifest):
    path = built_manifest
    manifest = json.loads(path.read_text())
    assert manifest["generator"] == "persian-light"
    assert manifest["version"] == __version__
    kinds = {a["kind"] for a in manifest["assets"]}
    assert kinds == {
        "glass",
        "pattern-svg",
        "mesh",
        "plan-svg",
        "layout",
        "carpet",
        "impulse-response",
        "space",
        "wall-texture",
        "bed",
        "texture",
        "shade",  # the hub's shadow lamp
        "sound",  # ambient loops and footsteps (core/ambience.py)
        "book-page",  # the Book's manuscript pages (persia/manuscript.py)
        "book-layout",  # where their text goes
        "book-text",  # the Hafez it holds (persia/divan.py)
        "surface",  # the generated plaster and paving tiles (core/materials.py)
        "music",  # the dastgāh modes and the instruments' voices (persia/dastgah.py)
        "glass-frame",  # the hall's windows without glass, for drafted patterns
        "drafting",  # the drafting table's tilings and palettes (persia/drafting.py)
        "stars",  # the Bright Star Catalogue for the hub's night sky (core/stars.py)
        "clouds",  # the cloud field over the courts (core/weather.py)
        "moon",  # the moon's face, lit by its phase (core/moon.py)
    }
    layouts = [a["id"] for a in manifest["assets"] if a["kind"] == "layout"]
    assert layouts == ["nasir-al-mulk", "first-playable"]  # the default space comes first
    for a in manifest["assets"]:
        assert (path.parent / a["path"]).is_file()
    # Mesh assets carry their bounds, so a viewer can load the nearest first (pl-tv7.4).
    for a in manifest["assets"]:
        if a["kind"] == "mesh" and a["path"].endswith(".glb"):
            lo, hi = a["bounds"]
            assert all(a < b for a, b in zip(lo, hi, strict=True)), a["id"]


def test_main_build_assets(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "WORLDS", (PLAIN,))
    assert main(["build-assets", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "manifest.json").exists()
    assert "manifest.json" in capsys.readouterr().out


def test_main_requires_a_command():
    with pytest.raises(SystemExit):
        main([])


def test_assets_are_namespaced_by_world(built_manifest):
    manifest = json.loads(built_manifest.read_text())
    worlds = [w["id"] for w in manifest["worlds"]]
    assert worlds == ["persia"]
    for a in manifest["assets"]:
        assert a["world"] in [*worlds, "shared"]
        assert a["path"].startswith(f"{a['world']}/")


def test_core_never_imports_a_world():
    import ast
    import pathlib

    import persian_light.core as core

    for module in pathlib.Path(core.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(module.read_text())):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("persian_light.persia"), module.name
            if isinstance(node, ast.Import):
                assert not any(n.name.startswith("persian_light.persia") for n in node.names)
