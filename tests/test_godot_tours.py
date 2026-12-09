"""A tour films the same whatever the keyboard and mouse do meanwhile (pl-iwu)."""

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")


def left_by_input(assets, *arguments):
    """Where the scene stands after a second of keys and mouse (tools/godot_tour_input.gd)."""
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    script = ROOT / "tools" / "godot_tour_input.gd"
    command = [GODOT, "--headless", "--fixed-fps", "60", "--path", ROOT / "godot"]
    command += ["--script", script, "--", "--assets", assets, "--mute", *arguments]
    run = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=120)
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL left ")]
    assert lines, run.stdout + run.stderr
    left = json.loads(lines[0].removeprefix("PL left "))
    assert left["held"]  # the keys did reach Godot
    return left


def test_input_moves_you_when_there_is_no_tour(plain_assets):
    left = left_by_input(plain_assets, "--hour", "10", "--day", "80")
    assert left["aloft"]  # V
    assert left["hour"] > 10.1
    assert left["day"] > 80


@pytest.mark.parametrize(
    "aerial", [None, {"yaw": 40, "pitch": 45, "distance": 30, "centre": [0, 0, 0]}]
)
def test_a_tour_ignores_input(plain_assets, tmp_path, aerial):
    shot = {"eye": [2, 1.6, -2], "target": [3, 1.6, -2], "hour": 10, "day": 80, "seconds": 60}
    if aerial:
        shot["aerial"] = aerial
    tour = tmp_path / "still.json"
    tour.write_text(json.dumps({"shots": [shot]}))
    left = left_by_input(plain_assets, "--tour", tour)
    assert left["feet"] == pytest.approx([2, -2], abs=1e-5)
    assert left["walker"] == pytest.approx([-1.5707963, 0], abs=1e-5)
    assert (left["hour"], left["day"], left["aloft"]) == (10, 80, bool(aerial))
    if aerial:
        assert left["aerial"] == pytest.approx([0, 0, 0.6981317, 0.7853982, 30], abs=1e-5)
