"""Sun through the dome's stained glass is coloured wherever it lands in the square room
below: on the walls and in the corners, outside the drum's circle, as on the floor (pl-g4d)."""

import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")


# In the chamber on a spring afternoon: the drum's sunlit windows fall on the east wall.
AFTERNOON = "--eye 22.6,1.6,26.5 --target 14.5,2.4,19.5 --hour 15 --day 80 --clouds 0"


def photograph(where, shot):
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    command = (
        f"{GODOT} --path {ROOT / 'godot'} --resolution 1280x720 --fixed-fps 30 res://main.tscn"
    )
    command += f" -- {where} --bare --clean --mute --frames 60 --shot {shot}"
    run = subprocess.run(command.split(), capture_output=True, text=True, timeout=120)
    assert shot.exists(), run.stdout[-2000:] + run.stderr[-2000:]
    return np.asarray(Image.open(shot).convert("RGB"), float)


@pytest.fixture(scope="module")
def afternoon(tmp_path_factory):
    return photograph(AFTERNOON, tmp_path_factory.mktemp("dome") / "wall.png")


def test_sun_through_the_drum_colours_the_walls(afternoon):
    wall = afternoon[:320, 860:]  # beside the door
    lit = wall[wall.max(axis=2) > 30]  # blue glass is dark
    assert len(lit) > 2000  # the sun is on it
    blue = (lit[:, 2] > 1.15 * lit[:, 0]).mean()
    assert blue > 0.25  # the glass is mostly blue; plain sun on plaster is cream


def test_no_sun_leaks_in_along_the_corner(afternoon):
    corner = afternoon[230:480, 660:710].max(axis=2)  # the walls' joint, left of the door
    assert corner.max() < 110  # in shade: the leak was a line of full sun


def test_no_sun_leaks_in_under_the_wall_with_the_door(tmp_path):
    """The owner saw it: a white line along the floor, beside the door."""
    image = photograph("--view chamber --hour 9 --day 172 --clouds 0", tmp_path / "foot.png")
    foot = image[600:700, 700:820].max(axis=2)  # the wall's foot, between the corner and door
    assert foot.max() < 110
