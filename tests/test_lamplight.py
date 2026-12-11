"""How brightly the lamps burn (pl-co2): a level of their own each night, and the player's."""

import pytest

from persian_light.core.lamplight import BRIGHTEST, HIGH, LOW, STEP, night_level, night_of, turned


def test_each_night_has_its_own_level_within_the_range():
    levels = [night_level(n) for n in range(1, 366)]
    assert min(levels) >= LOW and max(levels) <= HIGH
    assert len({round(x, 3) for x in levels}) > 100  # nights differ
    assert max(levels) - min(levels) > 0.8 * (HIGH - LOW)  # and use the range


def test_the_same_night_always_burns_the_same():
    assert night_level(355) == night_level(355)


def test_a_night_runs_from_noon_to_noon():
    """The level doesn't jump at midnight: the small hours belong to the evening before."""
    assert night_of(355, 23.0) == night_of(356, 2.0) == 355
    assert night_of(355.6, 20.0) == 355  # the clock's day sweeps continuously
    assert night_of(356, 13.0) == 356


def test_the_player_turns_them_down_to_out_and_up_to_the_brightest():
    assert turned(1.0, -1) == pytest.approx(1.0 - STEP)
    level = 1.0
    for _ in range(50):
        level = turned(level, -1)
    assert level == 0.0
    for _ in range(50):
        level = turned(level, +1)
    assert level == BRIGHTEST
