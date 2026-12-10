from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from persian_light.core import sunlight
from persian_light.core.layout import Column, WallPlane
from persian_light.core.sunlight import lit_through
from persian_light.persia import first_playable as fp
from persian_light.persia.nasir_al_mulk import nasir_al_mulk
from persian_light.persia.windows import GLASS_HALL_PANEL
from persian_light.persia.world import SHIRAZ


def sun_direction(hour, day):
    return sunlight.sun_direction(hour, day, SHIRAZ.latitude)


@pytest.fixture(scope="module")
def base():
    return nasir_al_mulk(("glass-a",), ("c1", "c2", "c3"))


@pytest.fixture(scope="module")
def play(base):
    return fp.first_playable(base)


def test_the_sun_matches_the_viewer():
    # Equinox noon: the sun stands at 90° minus the latitude, due south.
    x, y, z = sun_direction(12.0, 80)
    assert np.degrees(np.arcsin(y)) == pytest.approx(90 - SHIRAZ.latitude, abs=1.0)
    assert z < 0 and abs(x) < 1e-9
    # A winter morning: low in the south-east.
    x, y, z = sun_direction(8.0, 355)
    assert x > 0 and z < 0 and 0 < y < 0.3


def test_light_through_an_opening_stops_at_a_column():
    wall = WallPlane((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))  # x = 0, facing −x
    square = [(-1.0, 0.0), (1.0, 0.0), (1.0, 2.0), (-1.0, 2.0)]
    sun = (0.8, 0.6, 0.0)
    point = (-4.0, -2.0, 0.0)  # 4 m out, its ray climbs 3 m and meets the wall at height 1
    assert lit_through(point, sun, wall, square)
    assert not lit_through(point, sun, wall, [(2.0, 0.0), (3.0, 0.0), (3.0, 1.0)])
    in_the_way = Column((-2.0, 0.0), 0.3, 3.0, base=-3.0)
    assert not lit_through(point, sun, wall, square, [in_the_way])
    behind = Column((-6.0, 0.0), 0.3, 3.0, base=-3.0)
    assert lit_through(point, sun, wall, square, [behind])


def test_one_arch_is_split_off_the_halls_glass(base, play):
    def window_outlines(layout):
        return [o for o in layout.room("hall").openings[1] if o.kind == "window"]

    (main,) = window_outlines(base)
    main_play, broken = window_outlines(play)
    assert len(main_play.outlines) == len(main.outlines) - 1 == 5  # door and broken arch out
    assert broken.id == fp.PANE_ID and broken.glass == (fp.OPEN,)  # empty: clear to the light
    arch = np.asarray(GLASS_HALL_PANEL.windows[fp.BROKEN].outline())
    assert np.allclose(np.asarray(broken.outlines[0]), arch, atol=1e-5)
    # The hole in the wall is the same: the court's view of it is unchanged (but for the
    # dome chamber's door, shut until the window is mended).
    court = play.room("court")
    reopened = {i: tuple(replace(o, shut=False) for o in ops) for i, ops in court.openings.items()}
    assert replace(court, openings=reopened) == base.room("court")
    assert base.room("hall").openings[1][0].glass == ("glass-a",)  # the normal world untouched


def test_the_restored_window_lights_the_inscription_only_on_winter_mornings(play):
    hours = np.arange(6.5, 17.5, 1 / 30)
    day = fp.START_DAY  # 1 February
    lit = [h for h in hours if fp.inscription_lit(play, sun_direction(h, day))]
    assert lit, "the puzzle can't be solved on its start date"
    assert min(lit) > 7.2 and max(lit) < 8.1  # half an hour or so, early in the morning
    assert not fp.inscription_lit(play, sun_direction(fp.START_HOUR, day))  # not at the start
    assert not any(fp.inscription_lit(play, sun_direction(h, 172)) for h in hours[::3])  # summer


def test_the_buildings_round_the_court_shade_the_halls_southern_glass(play):
    # 9:30 on 21 Dec: follow the sun's ray in through the southernmost window's middle to the
    # floor. Without the buildings that spot is lit; the court's south wall and the dome
    # chamber, across the court, put it in shadow (the Cycles reference showed this).
    hall = play.room("hall")
    east = hall.wall_plane(1)
    win = GLASS_HALL_PANEL.windows[0]
    arch = [tuple(map(float, q)) for q in win.outline()]
    sun = np.array(sun_direction(9.5, 355))
    through = np.array(east.to_world(win.center_x, 2.5))
    floor = through - sun * ((through[1] - 0.02) / sun[1])
    assert lit_through(tuple(floor), tuple(sun), east, arch)
    assert not lit_through(tuple(floor), tuple(sun), east, arch, (), play.massing())


def test_the_target_is_one_choice_among_distinct_ones():
    designs = fp.candidates()
    target = fp.candidate_id(fp.TARGET.tiling, fp.TARGET.contact_angle)
    assert target in designs and designs[target] == fp.TARGET
    assert len(set(designs.values())) == len(designs) == 16
    assert fp.TARGET.tiling != "4.8.8"  # not the neighbouring windows' design
    for angles in fp.ANGLES.values():
        assert min(np.diff(angles)) >= 10  # far enough apart to tell by eye


def test_the_empty_arch_is_clear_exactly_over_its_opening():
    panel = fp.broken_panel()
    image = np.asarray(fp.render_open())
    win = GLASS_HALL_PANEL.windows[fp.BROKEN]
    inside = panel.to_px(np.array([[win.center_x, 2.0]]))[0].astype(int)
    outside = panel.to_px(np.array([[panel.x0 + 0.05, 2.0]]))[0].astype(int)
    assert tuple(image[inside[1], inside[0]]) == (*fp.CLEAR, 255)
    assert image[outside[1], outside[0], 3] == 0


def test_the_shards_lie_whole_on_the_floor_at_the_arch_s_foot(play):
    hall = play.room("hall")
    on_floor = fp.floor_shards()
    assert len(on_floor) == len(fp.shards()) == len(fp.SHARD_FLOOR)
    for i, (a, b) in enumerate(zip(fp.shards(), on_floor, strict=True)):
        assert b.area == pytest.approx(a.area)  # moved and turned, not resized
        assert hall.polygon.buffer(-0.05).contains(b)
        assert all(not b.intersects(c) for c in on_floor[i + 1 :])  # none on top of another
        (fx, fz), _ = fp.SHARD_FLOOR[i]
        wx, wy = fp.floor_to_window(i, fx, fz)
        assert Point(wx, wy).distance(a.centroid) < 1e-9
    # The floor texture shows the target's glass at a shard's centre, nothing between shards.
    image = np.asarray(fp.render_floor_shards(px_per_m=100))
    x0, _, z0, _ = fp.floor_rect()
    (fx, fz), _ = fp.SHARD_FLOOR[0]
    assert image[int((fz - z0) * 100), int((fx - x0) * 100), 3] == 255
    gap = (5.9, GLASS_HALL_PANEL.windows[fp.BROKEN].center_x - 0.25)
    assert not any(b.contains(Point(gap)) for b in on_floor)
    assert image[int((gap[1] - z0) * 100), int((gap[0] - x0) * 100), 3] == 0


def test_the_puzzle_json_names_what_the_viewer_needs(play):
    data = fp.puzzle_json(play)
    assets = {c["asset"] for s in data["symmetries"] for c in s["candidates"]}
    assert assets == set(fp.candidates()) and data["target"] in assets
    assert [s["points"] for s in data["symmetries"]] == [6, 8, 10, 12]
    assert data["inscription"]["normal"] == [1.0, 0.0, 0.0]  # the west wall faces east
    ids = {o.id for o in play.room("hall").openings[1]}
    assert data["pane"] in ids
    views = {v.id: v for v in play.views}
    assert play.views[0].id == "broken"
    walkable = play.walkable()
    assert data["open"] == fp.OPEN and data["floor"]["asset"] == fp.FLOOR_SHARDS
    for shard in data["shards"]:  # each floor point maps back into the broken arch
        assert Polygon(data["arch"]).contains(Point(shard["window"]))
    for vid in ("broken", "inscription"):
        assert walkable.contains(Point(views[vid].eye[0], views[vid].eye[2])), vid


def test_the_kaleidoscope_lies_on_the_hammam_pools_rim_within_reach(play):
    x, y, z = fp.kaleidoscope_position(play)
    hammam = play.room("hammam")
    assert hammam.polygon.contains(Point(x, z))
    pool = next(
        p
        for p in play.pools
        if p.base == hammam.level and p.width == p.length and hammam.polygon.covers(p.footprint)
    )
    assert pool.footprint.contains(Point(x, z)) and y == pytest.approx(
        pool.base + pool.rim_height + 0.04
    )
    # You can stand close enough to take it.
    walkable = play.walkable()
    reach = Point(x, z).buffer(fp.KALEIDOSCOPE_REACH * 0.9)
    assert walkable.intersection(reach).area > 0.5
    assert fp.puzzle_json(play)["kaleidoscope"]["position"] == [x, y, z]


def test_the_sun_through_the_empty_arch_falls_on_the_shards_on_mornings(play):
    for day in (355, 80, 172):
        lit = [h for h in np.arange(5, 19, 0.25) if fp.sun_on_shards(play, sun_direction(h, day))]
        assert lit, day
        assert max(lit) < 12 and min(lit) > 5  # after sunrise, before noon
    # On the start date the shards are sunlit about 7:50-9:35 and 10:25-11:40, the dome's
    # shadow between (the 9:45 start is in it); the panel is lit about 7:20-8:00. Mend the
    # window, then find the panel the same morning.
    assert fp.sun_on_shards(play, sun_direction(8.5, fp.START_DAY))
    assert not fp.sun_on_shards(play, sun_direction(fp.START_HOUR, fp.START_DAY))
    assert not fp.sun_on_shards(play, sun_direction(15.0, 355))


def test_the_viewer_knows_where_the_shards_are_and_what_the_space_says(play):
    data = fp.puzzle_json(play)
    rings = [Polygon(r["ring"]) for r in data["shards"]]
    for ring, shard in zip(rings, fp.floor_shards(), strict=True):
        assert ring.contains(shard)  # the aiming outline takes in the whole shard
    assert "baths" in data["window_hint"] and data["restored_hint"]


def _component(area, x, z):
    """The piece of the walkable area holding plan point (x, z), or None."""
    return next((p for p in area.geoms if p.contains(Point(x, z))), None)


def test_the_dome_chamber_opens_only_when_the_window_is_mended(base, play):
    start = play.views[0].eye  # in the hall, by the broken window
    dome = play.room("dome").polygon.centroid
    kaleidoscope = fp.kaleidoscope_position(play)
    shut, opened = play.walkable(), play.walkable(include_shut=True)

    here = _component(shut, start[0], start[2])
    assert here is not None and not here.contains(dome)  # the dome is out of reach
    # ...but the kaleidoscope isn't: the hall's door, the court and the stair are open.
    reach = Point(kaleidoscope[0], kaleidoscope[2]).buffer(fp.KALEIDOSCOPE_REACH * 0.9)
    assert here.intersection(reach).area > 0.5
    assert _component(opened, start[0], start[2]).contains(dome)  # once mended, it is

    # Shut doors, named for the viewer; the normal world has none.
    data = play.to_json()
    shut_ids = {
        o["id"] for r in data["rooms"] for w in r["walls"] for o in w["openings"] if o.get("shut")
    }
    assert shut_ids == set(fp.SHUT_DOORS) == set(fp.puzzle_json(play)["opens"])
    assert "walkable_open" in data and "walkable_open" not in base.to_json()
    assert not any(o.shut for r in base.rooms for ops in r.openings.values() for o in ops)


def test_no_view_button_carries_you_past_the_shut_door(play):
    dome = play.room("dome").polygon
    assert not any(dome.contains(Point(v.eye[0], v.eye[2])) for v in play.views)
