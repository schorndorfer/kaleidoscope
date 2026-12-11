import json
import struct

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from persian_light.core.acoustics import room_acoustics
from persian_light.core.gltf import with_vertex_color_material
from persian_light.core.space_gltf import space_scene
from persian_light.persia.courtyard import COURT_HEIGHT, COURT_LENGTH, COURT_X1, FACADE_BAY
from persian_light.persia.glass import GlassDesign, render_glass
from persian_light.persia.glass_hall import glass_hall
from persian_light.persia.iwan import build_iwan, dims
from persian_light.persia.muqarnas import build_mesh, opening_outline
from persian_light.persia.nasir_al_mulk import IWAN, IWAN_AT, IWAN_TURN, nasir_al_mulk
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
        x0, z0, x1, z1 = room.polygon.bounds
        inset = min(0.5, (x1 - x0) / 4, (z1 - z0) / 4)  # the dome chamber's passage is 0.6 m deep
        assert area.intersects(room.polygon.buffer(-inset)), room.id


def test_every_door_has_a_door_back_in_the_same_place(complex_):
    doors = []
    for room in complex_.rooms:
        for index, openings in room.openings.items():
            for o in openings:
                if o.kind == "door":
                    ring = np.array(_world_ring(room, index, o.outlines[0]))
                    doors.append((room.id, o.to, ring))
    assert len(doors) == 26  # thirteen doorways (the baths' three through walls), seen both ways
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
        "vestibule-passage-court": True,
        "vestibule-passage-in": False,
        "vestibule-door": False,
        "hall-east-door-3": True,
        "dome-passage-court": True,
        "dome-passage-in": False,
        "dome-door": False,
        "iwan-door": True,
        "court-north-door": False,  # the court is lit by its own sky
        "court-west-door": False,
        "court-south-door": False,
        "court-east-iwan": False,
        "vestibule-hammam": False,  # down to the hammam: no sky that way
        "stair-up": False,
        "stair-down": False,
        "sarbineh-west": False,  # the cold hall, the bent passage
        "sarbineh-east": False,
        "dalan-in": False,
        "dalan-out": False,
        "hammam-door": False,
        "stair-sarbineh-in": False,  # and through the walls between them
        "stair-sarbineh-out": False,
        "sarbineh-dalan-in": False,
        "sarbineh-dalan-out": False,
        "dalan-hammam-in": False,
        "dalan-hammam-out": False,
    }


def test_each_space_has_its_own_light_and_the_walk_starts_in_the_dim_vestibule(complex_):
    light = {r.id: r.daylight for r in complex_.rooms}
    assert light["stair"] < light["vestibule"] < light["hammam"] < light["dome"]
    assert light["dome"] < light["dome-passage"] < light["hall"] < light["iwan"] < light["court"]
    haze = {r["id"]: r["haze"] for r in complex_.to_json()["rooms"]}
    assert haze["dome"] > haze["hall"] == 1  # its high windows' beams are thin
    ceilings = {r["id"]: r["ceiling"] for r in complex_.to_json()["rooms"]}
    assert ceilings == {
        "vestibule": "flat",
        "court": "open",
        "iwan": "shell",
        "hall": "vaults",
        "dome": "dome",
        "dome-passage": "shell",
        "vestibule-passage": "shell",
        "stair": "stair",
        "sarbineh": "dome",
        "dalan": "flat",
        "hammam": "vaults",
        "stair-sarbineh": "shell",
        "sarbineh-dalan": "shell",
        "dalan-hammam": "shell",
    }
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
    # The iwan's walls and vault are its mesh; the hood is placed twice, stored once.
    assert "iwan/floor" in names and not any(n and n.startswith("iwan/wall") for n in names)


def _placed(plan_points, at=IWAN_AT, turn=IWAN_TURN):
    """Iwan/hood plan points (x, y, z up) to the world, as the renderers place them: the
    glTF's (x, z, −y), then turned about the vertical and moved to ``at``."""
    p = np.asarray(plan_points, dtype=float)
    local = np.column_stack([p[:, 0], p[:, 2], -p[:, 1]])
    t = np.radians(turn)
    x = local[:, 0] * np.cos(t) + local[:, 2] * np.sin(t)
    z = -local[:, 0] * np.sin(t) + local[:, 2] * np.cos(t)
    return np.column_stack([x, local[:, 1], z]) + np.asarray(at)


def test_the_iwans_arch_is_the_doorway_cut_in_the_court_wall(complex_):
    court = complex_.room("court")
    (door,) = court.openings[1]
    ring = np.array(_world_ring(court, 1, door.outlines[0]))
    mesh = build_iwan(IWAN, n=48)
    parts = np.array(mesh.face_parts)
    reveal = _placed(mesh.vertices[np.unique(mesh.faces[parts == "reveal"])])
    back = reveal[np.isclose(reveal[:, 0], COURT_X1)]  # the reveal's edge on the wall
    assert len(back) and np.allclose(ring[:, 0], COURT_X1)
    for p in back:
        assert np.min(np.linalg.norm(ring - p, axis=1)) < 1e-6


def test_the_hood_closes_the_back_of_the_iwan(complex_):
    iwan = complex_.room("iwan")
    (hood,) = iwan.openings[1]
    assert hood.kind == "niche"
    edge = _placed([(x, 0.0, z) for x, z in opening_outline(build_mesh(IWAN.hood))])
    niche = np.array(_world_ring(iwan, 1, hood.outlines[0]))
    assert np.allclose(sorted(map(tuple, edge.round(5))), sorted(map(tuple, niche.round(5))))


def test_the_pishtaq_spans_two_whole_bays_and_rises_above_the_court(complex_):
    width = IWAN.span + 2 * IWAN.frame
    assert width == pytest.approx(2 * FACADE_BAY)
    # Centred on the wall, which is a whole number of bays: its edges fall on bay lines.
    for edge in (-width / 2, width / 2):
        assert ((edge + COURT_LENGTH / 2) / FACADE_BAY) == pytest.approx(
            round((edge + COURT_LENGTH / 2) / FACADE_BAY)
        )
    d = dims(IWAN)
    assert d.top > COURT_HEIGHT and d.roof >= COURT_HEIGHT  # the block hides behind the wall


def test_you_can_walk_under_the_iwan_but_not_through_its_pishtaq(complex_):
    walkable = complex_.walkable()
    views = {v.id: v for v in complex_.views}
    for vid in ("iwan", "hood"):
        assert walkable.contains(Point(views[vid].eye[0], views[vid].eye[2])), vid
    under_hood = Point(IWAN_AT[0] + 0.5, 0.0)  # in the hood's semicircular niche
    assert walkable.contains(under_hood)
    wing = Point(COURT_X1 - 0.25, IWAN.half + IWAN.frame / 2)
    assert not walkable.contains(wing)


def test_the_layout_names_its_roofs():
    """Renderers take these nodes off for the bird's-eye view, and seal their edges from the sun
    (pl-8xw.5). The stair's soffit stays on from above: its steps are in the same mesh."""
    roofs = {r["node"]: r["cutaway"] for r in nasir_al_mulk(("g",), ()).to_json()["roofs"]}
    assert roofs == {
        "vestibule/ceiling": True,
        "dalan/ceiling": True,
        "glass-hall-vaults/vault": True,
        "glass-hall-vaults/arch": True,
        "glass-hall-vaults/soffit": True,
        "dome-chamber": True,
        "dome-chamber/dome": True,
        "dome-base": True,
        "muqarnas-iwan": True,
        "muqarnas-iwan/vault": True,
        "hammam-sarbineh-dome": True,
        "hammam-vaults": True,
        "hammam-stair": False,
    }
