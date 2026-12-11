"""The first resonance's light test (pl-0z9.4): a whole eight-pointed star of light, from a
window set at the drafting table, centred in the Glass Hall's niche. These prove what doesn't
answer; that something does is the studio's sealed test."""

import pytest

from persian_light.core.sunlight import lit_through, sun_direction
from persian_light.persia import build, resonance
from persian_light.persia.glass import pattern_origin
from persian_light.persia.windows import GLASS_HALL_PANEL as P

LAT = 29.6


@pytest.fixture(scope="module")
def layout():
    return build._layout()


def test_nothing_answers_at_night_or_with_nothing_set(layout):
    every = ["east:4.8.8:62:Shiraz:0.5"]
    assert not resonance.niche_answers(layout, every, 172, 2.0)
    assert not resonance.niche_answers(layout, every, 172, 21.0)
    for day in range(1, 366, 15):
        for hour in (6.0, 6.5, 7.0, 7.5):
            assert not resonance.niche_answers(layout, [], day, hour)


def test_a_six_pointed_star_never_answers(layout):
    every = [
        f"east-{k}:6.6.6:30:Kashan:{s}"
        for k, s in zip(range(1, 7), (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), strict=True)
    ]
    for day in range(20, 330, 4):
        for hour in [5.8 + m / 20 for m in range(40)]:
            assert not resonance.niche_answers(layout, every, day, hour)


def test_light_through_the_door_isnt_glass(layout):
    """The middle arch, opposite the niche, is the open door: its light is plain."""
    sun = sun_direction(6.6, 80, LAT)
    point = (resonance.NICHE_X, 1.5, resonance.NICHE_Z)
    hall = layout.room("hall")
    door = [tuple(map(float, q)) for q in P.windows[P.doors[0]].outline()]
    (east,) = (w for w, os in hall.openings.items() if any(o.id == "hall-east-glass" for o in os))
    assert lit_through(point, sun, hall.wall_plane(east), door)
    assert resonance.through_glass(layout, sun, point, frozenset(range(6))) is None


def test_the_sash_cant_reach_the_niche_but_an_open_head_can(layout):
    """Task 1's finding, kept: light reaching the niche comes through the arch heads."""
    reached = {False: 0, True: 0}
    for day in range(20, 330, 3):
        for hour in [5.8 + m / 30 for m in range(60)]:
            sun = sun_direction(hour, day, LAT)
            for y in (1.0, 1.5, 2.0):
                p = (resonance.NICHE_X, y, resonance.NICHE_Z)
                for heads in (False, True):
                    if resonance.through_glass(
                        layout, sun, p, frozenset(range(6)) if heads else frozenset()
                    ):
                        reached[heads] += 1
    assert reached[False] == 0 and reached[True] > 50


def test_star_at_finds_the_star_and_its_points():
    from persian_light.persia.glass import REFERENCE_PX_PER_M, GlassDesign
    from persian_light.persia.pattern import edge_for_radius, star_pattern

    W, H = P.size_px
    edge = edge_for_radius(
        "4.8.8", GlassDesign("", 0, "").star_radius_px * P.px_per_m / REFERENCE_PX_PER_M * 0.5
    )
    cells = star_pattern("4.8.8", 62, (0, 0, W, H), edge=edge, origin=pattern_origin(P))
    octagon = next(
        c for c in cells if len(c.tile.vertices) == 8 and 1000 < c.tile.center[0] < W - 1000
    )
    square = next(
        c for c in cells if len(c.tile.vertices) == 4 and 1000 < c.tile.center[0] < W - 1000
    )
    said = "east-3:4.8.8:62:Shiraz:0.5"
    hit = resonance.star_at(said, tuple(octagon.tile.center))
    assert hit is not None and hit[1] == 8
    assert resonance.star_at(said, tuple(square.tile.center))[1] == 4
    corner = tuple(octagon.tile.vertices[0])
    assert resonance.star_at(said, corner) is None  # a tile's corner: ground glass, not a star


def test_a_whole_centred_eight_pointed_star_and_nothing_less():
    on = (4, 8)
    ring = [(1, 8), None, (2, 4), None, (3, 8), None, (5, 4), None]
    assert resonance._whole_star([on] * 5, ring, 0.05)
    assert not resonance._whole_star(
        [on] * 5, ring, resonance.CENTRE_TOLERANCE + 0.05
    )  # off centre
    assert not resonance._whole_star([on] * 5, [on, *ring[1:]], 0.05)  # spills past the ring
    assert not resonance._whole_star([on] * 4 + [None], ring, 0.05)  # cut by the frame
    assert not resonance._whole_star([(4, 6)] * 5, ring, 0.05)  # six-pointed
    assert not resonance._whole_star([on] * 4 + [(7, 8)], ring, 0.05)  # two stars


def test_the_watch_answers_once_a_day(monkeypatch):
    calls = []
    monkeypatch.setattr(
        resonance, "niche_answers", lambda layout, record, day, hour: calls.append(1) or True
    )
    watch = resonance.NicheWatch(None)
    record = ["east-3:4.8.8:62:Shiraz:0.5"]
    assert watch.step(record, 120.0, 6.0)
    assert not any(watch.step(record, 120.0, 6.0 + m / 60) for m in range(1, 31))
    assert watch.step(record, 121.0, 6.0)
    assert not watch.step(record, 121.0, 6.1)
