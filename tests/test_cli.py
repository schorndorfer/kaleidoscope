import json

import pytest

from persian_light import __version__
from persian_light.cli import build_assets, main


def test_build_assets_writes_manifest(tmp_path):
    path = build_assets(tmp_path / "assets")
    manifest = json.loads(path.read_text())
    assert manifest["generator"] == "persian-light"
    assert manifest["version"] == __version__
    kinds = {a["kind"] for a in manifest["assets"]}
    assert kinds == {"glass", "pattern-svg", "mesh", "plan-svg", "layout", "carpet"}
    for a in manifest["assets"]:
        assert (path.parent / a["path"]).is_file()


def test_main_build_assets(tmp_path, capsys):
    assert main(["build-assets", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "manifest.json").exists()
    assert "manifest.json" in capsys.readouterr().out


def test_main_requires_a_command():
    with pytest.raises(SystemExit):
        main([])
