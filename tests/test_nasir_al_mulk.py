import json
import struct

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from persian_light.core.acoustics import room_acoustics
from persian_light.core.gltf import with_vertex_color_material
from persian_light.core.space_gltf import space_scene
from persian_light.persia.glass import GlassDesign, render_glass
from persian_light.persia.glass_hall import glass_hall
from persian_light.persia.nasir_al_mulk import nasir_al_mulk
from persian_light.persia.windows import GLASS_HALL_PANEL

CARPETS = ("c1", "c2", "c3")


@pytest.fixture(scope="module")
def complex_():
    return nasir_al_mulk(("glass-a",), CARPETS)


def _world_ring(room, index, ring):
    plane = room.wall_plane(index)
    return [plane.to_world(x, y) for x, y in ring]


def test_you_can_walk_from_the_vestibule_through_the_court_into_the_hall(complex_):
    walkable = complex_.walkable()
    assert len(walkable.geoms) == 1  # one connected floor
    (area,) = walkable.geoms
    for room in complex_.rooms:
        assert area.intersects(room.polygon.buffer(-1.0)), room.id


def test_every_door_has_a_door_back_in_the_same_place(complex_):
    doors = []
    for room in complex_.rooms:
        for index, openings in room.openings.items():
            for o in openings:
                if o.kind == "door":
                    ring = np.array(_world_ring(room, index, o.outlines[0]))
                    doors.append((room.id, o.to, ring))
    assert len(doors) == 6  # three doorways, each seen from both sides
    for here, there, ring in doors:
        back = [r for room, to, r in doors if room == there and to == here]
        assert len(back) == 1, (here, there)
        # The same arch in the world, traced from the other side (so in reverse order).
        assert np.allclose(sorted(map(tuple, ring)), sorted(map(tuple, back[0])), atol=1e-6)


def test_the_court_shows_the_halls_glass_from_outside(complex_):
    hall, court = complex_.room("hall"), complex_.room("court")
    glass = next(o for o in hall.openings[1] if o.kind == "window")
    seen = next(o for o in court.openings[3] if o.kind == "opening")
    assert len(seen.outlines) == len(glass.outlines) == 6  # the seventh orosi is the door
    inside = [Polygon([(p[2], p[1]) for p in _world_ring(hall, 1, r)]) for r in glass.outlines]
    outside = [Polygon([(p[2], p[1]) for p in _world_ring(court, 3, r)]) for r in seen.outlines]
    for a in inside:
        assert any(a.symmetric_difference(b).area < 1e-6 for b in outside)
    assert 3 in court.plain_walls  # brick round the orosi, no arcade


def test_sun_comes_through_doors_from_roofed_rooms_out_to_the_court(complex_):
    sunlit = {
        o["id"]: o["sunlit"]
        for r in complex_.to_json()["rooms"]
        for w in r["walls"]
        for o in w["openings"]
        if o["kind"] == "door"
    }
    assert sunlit == {
        "vestibule-door": True,
        "hall-east-door-3": True,
        "dome-door": True,
        "court-north-door": False,  # the court is lit by its own sky
        "court-west-door": False,
        "court-south-door": False,
    }


def test_each_space_has_its_own_light_and_the_walk_starts_in_the_dim_vestibule(complex_):
    light = {r.id: r.daylight for r in complex_.rooms}
    assert light["vestibule"] < light["dome"] < light["hall"] < light["court"]
    ceilings = {r["id"]: r["ceiling"] for r in complex_.to_json()["rooms"]}
    assert ceilings == {"vestibule": "flat", "court": "open", "hall": "vaults", "dome": "dome"}
    start = complex_.views[0]
    assert complex_.room("vestibule").polygon.contains(Point(start.eye[0], start.eye[2]))
    assert start.target[2] < start.eye[2]  # facing south, out through the door to the court


def test_reverb_can_be_computed_for_one_space_of_several(complex_):
    alone = room_acoustics(glass_hall(("glass-a",), CARPETS, door_to="court"))
    within = room_acoustics(complex_, rooms={"hall"})
    assert within.volume == pytest.approx(alone.volume)
    assert within.eyring == pytest.approx(alone.eyring)


def test_the_open_orosi_door_has_its_frame_but_no_glass():
    img = np.asarray(
        render_glass(GLASS_HALL_PANEL, GlassDesign("4.8.8", 62, "Shiraz"), supersample=1)
    )
    door, glazed = GLASS_HALL_PANEL.windows[3], GLASS_HALL_PANEL.windows[2]
    for win, alpha in ((door, 0), (glazed, 255)):
        x, y = GLASS_HALL_PANEL.to_px(np.array([[win.center_x, win.spring - 1.0]]))[0]
        assert img[round(y), round(x), 3] == alpha
    # The wooden frame round the doorway is still drawn.
    x, y = GLASS_HALL_PANEL.to_px(np.array([[door.center_x - door.width / 2, 1.0]]))[0]
    assert img[round(y), round(x), 3] == 255


def test_space_gltf_closes_the_vestibule_with_a_ceiling(complex_):
    scene = space_scene(complex_, {}, {})
    glb = with_vertex_color_material(scene.export(file_type="glb"))
    length = struct.unpack_from("<I", glb, 12)[0]
    names = {n.get("name") for n in json.loads(glb[20 : 20 + length])["nodes"]}
    assert {"vestibule/floor", "vestibule/ceiling", "court/floor", "hall/floor"} <= names
    assert "court/ceiling" not in names and "hall/ceiling" not in names
