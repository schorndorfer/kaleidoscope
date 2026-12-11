"""Godot's light in the baths (pl-g4d): nothing unseen in the way of their lamps."""

import pytest
from test_godot_dome_light import photograph


def test_the_cold_halls_lamps_light_its_walls_alike(tmp_path):
    """The earth behind its walls, which only casts shadows, reached through the 0.6 m walls
    between the baths' rooms and darkened the top of the wall in a hard-edged block."""
    # Down the middle, east from the stair's door: the north and south walls mirror each other.
    where = "--eye 30.4,-1.4,-21.6 --target 35.9,-1.4,-21.6 --hour 23 --day 355 --clouds 0"
    image = photograph(where, tmp_path / "night.png")
    # The plain east wall outside the niche and outside the door, mirrored about the middle: the
    # block hid the top of it, then a strip reached round the passage's corner beside the door.
    h, w = image.shape[:2]
    left = image[int(0.15 * h) : int(0.7 * h), int(0.24 * w) : int(0.275 * w)].mean()
    right = image[int(0.15 * h) : int(0.7 * h), int(0.725 * w) : int(0.76 * w)].mean()
    assert right == pytest.approx(left, rel=0.15)


def test_no_sun_leaks_in_along_the_passages_ceiling(tmp_path):
    where = "--eye 37.2,-1.4,-20.0 --target 37.6,-1.5,-26.0 --day 355 --hour 11.5 --clouds 0"
    image = photograph(where, tmp_path / "passage.png")
    top = image[:215, 400:660].max(axis=2)  # the ceiling's edges, above the lit door at the end
    assert top.max() < 120  # in shade: the leak was a line of full sun
