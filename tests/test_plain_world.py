"""A second world goes through the pipeline without an edit to core or the renderers
(pl-8xw.8). ``tools/frames.py plain`` draws it in each renderer; these check that it builds and
that Godot loads it."""

import json
import subprocess
from pathlib import Path

import pytest
from plain_world import PLAIN

from persian_light import cli

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")


@pytest.fixture(scope="module")
def assets(tmp_path_factory):
    out = tmp_path_factory.mktemp("assets")
    with pytest.MonkeyPatch.context() as m:
        m.setattr(cli, "WORLDS", (PLAIN,))
        cli.build_assets(out)
    return out


def test_it_builds_alone(assets):
    manifest = json.loads((assets / "manifest.json").read_text())
    assert [w["id"] for w in manifest["worlds"]] == ["plain"]
    assert {a["world"] for a in manifest["assets"]} == {"plain", "shared"}
    assert "persia" not in json.dumps([manifest["worlds"], manifest["assets"]])


@pytest.mark.parametrize("scene", ["main", "hub"])
def test_godot_loads_it(assets, scene):
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    command = [GODOT, "--headless", "--path", ROOT / "godot", "--quit-after", "30"]
    options = [f"res://{scene}.tscn", "--", "--assets", assets, "--mute", "--check_moon"]
    run = subprocess.run([*command, *options], capture_output=True, text=True, timeout=120)
    output = run.stdout + run.stderr
    assert "SCRIPT ERROR" not in output, output
    assert "Parse Error" not in output, output
    if scene == "main":
        assert "PL moon 1950 day 172.0 hour 12.00" in output, output
        assert f"PL loaded {assets}/plain/spaces/room.glb" in output, output
