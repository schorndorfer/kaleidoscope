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


def _disallowed_core_imports(source: str, depth: int = 1) -> list[str]:
    """Return any imports in a core module that reach outside ``persian_light.core``."""
    import ast

    def is_core(name: str) -> bool:
        return name == "persian_light.core" or name.startswith("persian_light.core.")

    bad: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if (alias.name == "persian_light" or alias.name.startswith("persian_light.")) and (
                    not is_core(alias.name)
                ):
                    bad.append(f"import {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.level > depth:
                target = "." * node.level + (node.module or "")
                names = ", ".join(a.name for a in node.names)
                bad.append(f"from {target} import {names}")
            elif node.level == 0 and node.module:
                if node.module == "persian_light":
                    for alias in node.names:
                        if alias.name != "core":
                            bad.append(f"from persian_light import {alias.name}")
                elif node.module.startswith("persian_light.") and not is_core(node.module):
                    bad.append(f"from {node.module} import ...")
    return bad


def test_core_never_imports_a_world():
    import pathlib

    core_root = pathlib.Path(__file__).resolve().parent.parent / "src" / "persian_light" / "core"
    assert core_root.is_dir()
    for module in sorted(core_root.rglob("*.py")):
        depth = len(module.relative_to(core_root).parts)
        bad = _disallowed_core_imports(module.read_text(), depth=depth)
        assert not bad, f"{module.relative_to(core_root)}: {bad}"


def test_core_import_guard_blocks_any_world_or_relative_escape():
    assert _disallowed_core_imports("from persian_light.core.mesh import Mesh") == []
    assert _disallowed_core_imports("from persian_light import core") == []
    assert _disallowed_core_imports("from . import mesh") == []
    assert _disallowed_core_imports("from .. import mesh", depth=2) == []
    assert _disallowed_core_imports("import numpy as np") == []

    for snippet in (
        "from persian_light.persia import hankin",
        "from persian_light.gothic import tracery",
        "from persian_light import gothic",
        "from persian_light import cli",
        "import persian_light.gothic",
        "import persian_light",
        "from ..persia import hankin",
        "from .. import gothic",
    ):
        assert _disallowed_core_imports(snippet), snippet
