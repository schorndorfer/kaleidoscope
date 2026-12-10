"""Godot's light in the vestibule (pl-g4d): the sun only through its door, and nothing unseen in
the way of its lamp."""

import pytest
from test_godot_dome_light import photograph


def test_no_sun_leaks_in_along_the_ceiling(tmp_path):
    where = "--eye 21.3,1.6,-19.5 --target 16.1,1.9,-23 --hour 9.5 --day 355 --clouds 0"
    image = photograph(where, tmp_path / "ceiling.png")
    top = image[20:130, 540:700].max(axis=2)  # the west wall's top, near the corner
    assert top.max() < 130  # in shade: the leak was a line of full sun


def test_its_lamp_lights_both_sides_alike(tmp_path):
    """The earth behind the bath's stair, which only casts shadows, reached into the room."""
    image = photograph("--view vestibule --hour 23 --day 355 --clouds 0", tmp_path / "lamp.png")
    left, right = image[580:700, 20:200].mean(), image[580:700, -200:-20].mean()
    assert left == pytest.approx(right, rel=0.2)
