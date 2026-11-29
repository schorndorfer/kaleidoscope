import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from persian_light.core.layout import Column, WallPlane
from persian_light.core.sunlight import SHIRAZ_LATITUDE, lit_through, sun_direction
from persian_light.persia import first_playable as fp
from persian_light.persia.glass import render_glass
from persian_light.persia.nasir_al_mulk import nasir_al_mulk
from persian_light.persia.windows import GLASS_HALL_PANEL


@pytest.fixture(scope="module")
def base():
    return nasir_al_mulk(("glass-a",), ("c1", "c2", "c3"))


@pytest.fixture(scope="module")
def play(base):
    return fp.first_playable(base)


def test_the_sun_matches_the_viewer():
    # Equinox noon: the sun stands at 90° minus the latitude, due south.
    x, y, z = sun_direction(12.0, 80)
    assert np.degrees(np.arcsin(y)) == pytest.approx(90 - SHIRAZ_LATITUDE, abs=1.0)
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
    assert broken.id == fp.PANE_ID and broken.glass == (fp.SHARDS,)
    arch = np.asarray(GLASS_HALL_PANEL.windows[fp.BROKEN].outline())
    assert np.allclose(np.asarray(broken.outlines[0]), arch, atol=1e-5)
    # The hole in the wall is the same: the court's view of it is unchanged.
    assert play.room("court") == base.room("court")
    assert base.room("hall").openings[1][0].glass == ("glass-a",)  # the normal world untouched


def test_the_restored_window_lights_the_inscription_only_on_winter_mornings(play):
    hours = np.arange(6.5, 17.5, 1 / 30)
    lit = [h for h in hours if fp.inscription_lit(play, sun_direction(h, 355))]
    assert lit, "the puzzle can't be solved on the solstice"
    assert min(lit) > 7.3 and max(lit) < 8.3  # a half-hour or so after the light comes up
    assert not fp.inscription_lit(play, sun_direction(9.5, 355))  # not at the start time
    assert not any(fp.inscription_lit(play, sun_direction(h, 172)) for h in hours[::3])  # summer


def test_the_target_is_one_choice_among_distinct_ones():
    designs = fp.candidates()
    target = fp.candidate_id(fp.TARGET.tiling, fp.TARGET.contact_angle)
    assert target in designs and designs[target] == fp.TARGET
    assert len(set(designs.values())) == len(designs) == 16
    assert fp.TARGET.tiling != "4.8.8"  # not the neighbouring windows' design
    for angles in fp.ANGLES.values():
        assert min(np.diff(angles)) >= 10  # far enough apart to tell by eye


def test_the_shards_are_the_target_set_in_dark_glass():
    panel = fp.broken_panel()
    target = render_glass(panel, fp.TARGET)
    shards = np.asarray(fp.with_shards(fp.dark(target), target))
    t = np.asarray(target)
    for shard in fp.shards():
        c = shard.representative_point()
        x, y = panel.to_px(np.array([[c.x, c.y]]))[0].astype(int)
        assert np.array_equal(shards[y, x], t[y, x])
    win = GLASS_HALL_PANEL.windows[fp.BROKEN]
    x, y = panel.to_px(np.array([[win.center_x, 0.3]]))[0].astype(int)  # low in the arch
    assert not any(s.contains(Point(win.center_x, 0.3)) for s in fp.shards())
    assert tuple(shards[y, x][:3]) == fp.DARK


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
    for vid in ("broken", "inscription"):
        assert walkable.contains(Point(views[vid].eye[0], views[vid].eye[2])), vid


def test_the_kaleidoscope_lies_on_the_hammam_pools_rim_within_reach(play):
    x, y, z = fp.kaleidoscope_position(play)
    hammam = play.room("hammam")
    assert hammam.polygon.contains(Point(x, z))
    pool = next(p for p in play.pools if p.base == hammam.level and p.width == p.length)
    assert pool.footprint.contains(Point(x, z)) and y == pytest.approx(
        pool.base + pool.rim_height + 0.04
    )
    # You can stand close enough to take it.
    walkable = play.walkable()
    reach = Point(x, z).buffer(fp.KALEIDOSCOPE_REACH * 0.9)
    assert walkable.intersection(reach).area > 0.5
    assert fp.puzzle_json(play)["kaleidoscope"]["position"] == [x, y, z]


def test_the_kaleidoscope_sees_by_the_sun_on_the_east_glass_only_in_the_morning(play):
    for day in (355, 80, 172):
        mornings = [
            h for h in np.arange(5, 19, 0.25) if fp.sun_on_shards(play, sun_direction(h, day))
        ]
        assert mornings, day
        assert max(mornings) < 12 and min(mornings) > 5  # after sunrise, before noon
    # The inscription's moment is inside the time the kaleidoscope works.
    assert fp.sun_on_shards(play, sun_direction(7.75, 355))


def test_the_viewer_knows_where_the_shards_are_and_what_the_space_says(play):
    data = fp.puzzle_json(play)
    rings = [Polygon(r) for r in data["shards"]]
    assert len(rings) == len(fp.shards())
    for shard in fp.shards():  # each shard is inside one of the outlines the viewer tests
        assert any(r.contains(shard.representative_point()) for r in rings)
    arch = Polygon(GLASS_HALL_PANEL.windows[fp.BROKEN].outline())
    assert sum(r.intersection(arch).area for r in rings) < 0.5 * arch.area  # mostly dark glass
    assert "baths" in data["window_hint"] and data["restored_hint"]
