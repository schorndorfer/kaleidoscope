"""Godot's eyes settle to what you look at, not only to the room you stand in (pl-d2t)."""

import json
import math
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")
DIM, BRIGHT = 0.15, 2.5
# A dim room (x 0 to 4) opening east into a bright court (x 4 to 20) by a door 2 m wide.
ZONES = [[0, 4, 0, 4, DIM], [4, 20, -8, 12, BRIGHT]]
WALKABLE = [
    {
        "outer": [
            [0.3, 0.3], [3.7, 0.3], [3.7, 1], [4.3, 1], [4.3, -7.7], [19.7, -7.7],
            [19.7, 11.7], [4.3, 11.7], [4.3, 3], [3.7, 3], [3.7, 3.7], [0.3, 3.7],
        ],
        "holes": [[[8, 1], [16, 1], [16, 3], [8, 3]]],
    }
]  # fmt: skip
EAST, WEST = -90, 90


def settle(*gazes, lamps=(), dark=0.0, level=1.0):
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    asked = json.dumps({"zones": ZONES, "walkable": WALKABLE, "gazes": gazes,
                        "lamps": lamps, "dark": dark, "level": level})  # fmt: skip
    script = ROOT / "tools" / "godot_eyes.gd"
    command = [GODOT, "--headless", "--path", ROOT / "godot", "--script", script, "--", asked]
    run = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=60)
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL eyes ")]
    assert lines, run.stdout + run.stderr
    return json.loads(lines[0].removeprefix("PL eyes "))


def test_facing_the_wall_they_settle_to_the_room():
    dim, bright, outside = settle([2, 2, WEST, 0], [12, 8, EAST, 0], [50, 50, EAST, 0])
    assert dim == pytest.approx(1 / math.sqrt(DIM))
    assert bright == pytest.approx(1 / math.sqrt(BRIGHT))
    assert outside == 1


def test_facing_a_bright_door_they_close_most_of_the_way():
    (toward,) = settle([2.5, 2, EAST, 0])
    stops = math.log2(toward * math.sqrt(DIM))
    assert -1.6 < stops < -1.2  # all the way to the court would be -2


def test_looking_at_the_floor_by_the_door_is_looking_at_the_room():
    (down,) = settle([2, 2, EAST, -60])
    assert down == pytest.approx(1 / math.sqrt(DIM))


def test_a_dim_room_seen_from_the_court_changes_nothing():
    (back,) = settle([7, 2, WEST, 0])
    assert back == pytest.approx(1 / math.sqrt(BRIGHT))


def test_turning_to_the_door_is_gradual():
    turn = settle(*([2, 2, yaw, 0] for yaw in range(-180, -89, 5)))
    assert all(b <= a + 1e-9 for a, b in zip(turn, turn[1:], strict=False))
    assert max(abs(math.log2(b / a)) for a, b in zip(turn, turn[1:], strict=False)) < 0.6


def test_by_lamplight_they_settle_alike_in_every_room_with_lamps():
    gaze = [2, 2, WEST, 0]
    assert settle(gaze, lamps=[0], dark=1.0) == pytest.approx([1.0])
    assert settle(gaze, lamps=[0], dark=0.0) == pytest.approx([1 / math.sqrt(DIM)])
    assert settle(gaze, lamps=[1], dark=1.0) == pytest.approx([1 / math.sqrt(DIM)])


def test_they_dont_make_up_for_the_lamps_level_until_turned_right_down():
    """pl-co2: so a turn of the keys shows; turned low, they open toward the room's own night."""
    gaze = [2, 2, WEST, 0]
    up, own, low, out = (settle(gaze, lamps=[0], dark=1.0, level=x)[0] for x in (2, 0.76, 0.25, 0))
    assert up == own == pytest.approx(1.0)
    assert low == pytest.approx(1 / math.sqrt(0.5))
    assert out == pytest.approx(1 / math.sqrt(DIM))
