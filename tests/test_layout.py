import json
from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from persian_light.core.bays import arch_rise
from persian_light.core.frame import to_engine
from persian_light.core.layout import (
    VAULT_LAP,
    WALK_MARGIN,
    Layout,
    Opening,
    PlacedMesh,
    Room,
    WallPlane,
)
from persian_light.persia.glass_hall import glass_hall
from persian_light.persia.muqarnas import MuqarnasSpec, build_mesh, opening_outline
from persian_light.persia.windows import GLASS_HALL_PANEL


@pytest.fixture(scope="module")
def hall() -> Layout:
    return glass_hall(("glass-a", "glass-b"))


def test_wall_plane_axes_are_orthonormal_and_right_handed():
    # An east wall at x = 10, seen from inside looking east: right = forward × up = +z.
    east = WallPlane(origin=(10.0, 0.0, 0.0), u=(0.0, 0.0, 1.0), v=(0.0, 1.0, 0.0))
    u, v, n = (np.array(a) for a in (east.u, east.v, east.normal))
    assert np.isclose(u @ v, 0) and np.isclose(u @ u, 1) and np.isclose(v @ v, 1)
    assert np.allclose(n, (-1.0, 0.0, 0.0))  # back into the room
    assert east.to_wall(east.to_world(1.5, 2.0)) == pytest.approx((1.5, 2.0))


def test_glass_is_in_the_east_wall_facing_into_the_hall(hall):
    room = hall.room("hall")
    plane = room.wall_plane(1)
    assert plane.origin == (6.5, 0.0, 0.0)
    assert plane.u == (0.0, 0.0, 1.0)  # wall x = world z
    assert plane.normal == (-1.0, 0.0, 0.0)  # facing west, into the hall
    assert room.openings[1][0].kind == "window"


def test_every_wall_normal_points_into_its_room(hall):
    for room in hall.rooms:
        poly = room.polygon
        for i in range(len(room.walls())):
            p = room.wall_plane(i)
            o, n = np.array(p.origin), np.array(p.normal)
            inward = o + 0.1 * n
            assert poly.contains(Point(inward[0], inward[2])), (room.id, i)


def test_clockwise_floor_is_rejected():
    with pytest.raises(ValueError, match="counter-clockwise"):
        Room("bad", floor=((0, 0), (0, 4), (4, 4), (4, 0)), height=3)


def test_openings_lie_within_their_walls(hall):
    room = hall.room("hall")
    for i, openings in room.openings.items():
        wall = Polygon(room.wall_outline(i))
        assert wall.is_valid
        for o in openings:
            assert wall.contains(o.polygon), o.id


def test_vaulted_walls_rise_in_arches_to_meet_the_vaults(hall):
    room = hall.room("hall")
    grid = room.bays
    assert grid is not None
    outline = room.wall_outline(1)  # east wall, along z
    tops = [y - VAULT_LAP for x, y in outline if y > 0]
    assert min(tops) == pytest.approx(grid.spring)  # at the bay lines
    assert max(tops) == pytest.approx(grid.spring + arch_rise(4.0, 0.0))  # mid-bay apex
    # Where the wall meets a vault, the vault surface has the same height (the wall goes on
    # a little behind it).
    for x, y in outline[2:]:
        if 0 < abs(x) < 13.99:
            assert grid.height(6.5, x) == pytest.approx(y - VAULT_LAP, abs=1e-6)


def test_hall_has_two_rows_of_six_columns(hall):
    columns = hall.all_columns()
    assert len(columns) == 12
    assert len({c.center[0] for c in columns}) == 2
    assert all(c.height == hall.room("hall").bays.spring for c in columns)


def test_niche_opening_follows_the_muqarnas_profile(hall):
    spec = MuqarnasSpec()
    niche = hall.room("hall").openings[3][0]  # west wall
    assert niche.kind == "niche" and niche.polygon.is_valid
    x0, y0, x1, y1 = niche.polygon.bounds
    assert (x0, x1) == pytest.approx((-spec.radius, spec.radius))
    assert (y0, y1) == pytest.approx((0.0, spec.crown_height))
    # Symmetric about the niche axis.
    assert len(niche.outlines) == 1
    xs = sorted(round(x, 6) for x, _ in niche.outlines[0])
    assert xs == sorted(-x for x in xs)


def test_opening_outline_is_a_simple_polygon_of_the_right_area():
    spec = MuqarnasSpec()
    outline = Polygon(opening_outline(build_mesh(spec)))
    assert outline.is_valid
    # Between the jambs-only rectangle and the full rectangle up to the crown.
    assert 2 * spec.radius * spec.spring < outline.area < 2 * spec.radius * spec.crown_height


def test_window_opening_carries_its_glass(hall):
    window = hall.room("hall").openings[1][0]
    # On its own the hall has nowhere to open onto, so all seven orosi are glazed.
    assert window.kind == "window" and window.panel == replace(GLASS_HALL_PANEL, doors=())
    assert window.glass == ("glass-a", "glass-b")
    assert len(window.outlines) == len(GLASS_HALL_PANEL.windows)
    for ring, arch in zip(window.outlines, GLASS_HALL_PANEL.windows, strict=True):
        assert Polygon(ring).is_valid
        assert Polygon(ring).area == pytest.approx(arch.polygon().area, rel=1e-6)


def test_walkable_keeps_clear_of_walls_but_reaches_into_the_niche(hall):
    area = hall.walkable()
    room = hall.room("hall").polygon
    assert area.contains(Point(0, 0))
    assert not area.contains(Point(6.5 - WALK_MARGIN / 2, 0))  # too close to the glass
    assert area.contains(Point(-7.5, 0))  # inside the niche, behind the west wall line
    assert not area.contains(Point(-7.0, 3.0))  # behind the wall beside the niche
    for poly in area.geoms:
        for x, z in poly.exterior.coords:
            near_niche = Point(-6.5, 0).distance(Point(x, z)) <= 2.0
            assert near_niche or room.buffer(-WALK_MARGIN + 1e-6).covers(Point(x, z))


def test_every_view_stands_on_walkable_floor(hall):
    area = hall.walkable()
    for view in hall.views:
        x, _, z = view.eye
        assert area.contains(Point(x, z)), view.id


def two_rooms(door: bool) -> Layout:
    a = Room("a", floor=((0, 0), (4, 0), (4, 4), (0, 4)), height=3)
    b = Room("b", floor=((4, 0), (8, 0), (8, 4), (4, 4)), height=3)
    if door:
        # Room a's east wall (index 1) runs from (4, 0) to (4, 4); a 1.2 m door in its middle.
        door_outline = ((-0.6, 0), (0.6, 0), (0.6, 2.2), (-0.6, 2.2))
        opening = Opening("ab", "door", (door_outline,), to="b")
        a = Room(a.id, a.floor, a.height, openings={1: (opening,)})
    return Layout("test", "Test", (a, b))


def test_doors_join_the_walkable_areas_of_rooms():
    assert len(two_rooms(door=False).walkable().geoms) == 2
    joined = two_rooms(door=True).walkable()
    assert len(joined.geoms) == 1
    assert joined.contains(Point(4.0, 2.0))  # standing in the doorway


def test_columns_cut_holes_in_the_walkable_area(hall):
    area = hall.walkable()
    for c in hall.all_columns():
        x, z = c.center
        assert not area.contains(Point(x, z))
        assert not area.contains(Point(x + c.radius + WALK_MARGIN / 2, z))  # too close
        assert area.contains(Point(x + c.radius + WALK_MARGIN + 0.05, z))


def test_obstacles_cut_holes_in_the_walkable_area():
    room = Room("r", floor=((0, 0), (6, 0), (6, 6), (0, 6)), height=3)
    column = ((2.8, 2.8), (3.2, 2.8), (3.2, 3.2), (2.8, 3.2))
    area = Layout("c", "C", (room,), obstacles=(column,)).walkable()
    assert len(area.geoms[0].interiors) == 1
    assert not area.contains(Point(3, 3)) and area.contains(Point(1, 1))


def test_layout_json_round_trips_through_the_manifest(built_manifest):
    manifest = json.loads(built_manifest.read_text())
    entry = next(a for a in manifest["assets"] if a["kind"] == "layout")
    data = json.loads((built_manifest.parent / entry["path"]).read_text())
    assert data["format"] == "persian-light-layout/1"
    walls = next(r for r in data["rooms"] if r["id"] == "hall")["walls"]
    # The east wall: the glass, and the open orosi door onto the court.
    assert [len(w["openings"]) for w in walls] == [0, 2, 0, 1]
    assert all(len(w["outline"]) > 4 for w in walls)  # arched tops
    glass_ids = {a["id"] for a in manifest["assets"] if a["kind"] == "glass"}
    drum = next(r for r in data["rooms"] if r["id"] == "dome")["dome"]["glass"]
    oculi = [
        g
        for r in data["rooms"]
        if r["id"] in ("hammam", "sarbineh")  # the hot hall's stars, the cold hall's eye
        for g in r["skylight"]["glass"]
    ]
    # Every glass design is offered somewhere: the hall's orosi, the dome's drum, the hammam,
    # or the first playable (its own layout).
    play_entry = next(a for a in manifest["assets"] if a["id"] == "first-playable")
    play = json.loads((built_manifest.parent / play_entry["path"]).read_text())["puzzle"]
    puzzle = {c["asset"] for s in play["symmetries"] for c in s["candidates"]}
    puzzle |= {"fp-open", "fp-hall-glass"}
    assert set(walls[1]["openings"][0]["glass"]) | set(drum) | set(oculi) | puzzle == glass_ids
    ring = data["walkable"][0]["outer"]
    assert ring[0] != ring[-1]  # rings are not closed; renderers close them
    assets = {a["id"] for a in manifest["assets"]}
    assert {o["asset"] for o in data["objects"]} <= assets
    assert {c["asset"] for c in data["columns"]} <= assets
    assert len(data["carpets"]) == 21 and {c["asset"] for c in data["carpets"]} <= assets
    acoustics = data["acoustics"]
    assert acoustics["impulse_response"] in assets
    # The voice comes first: it's the one the viewer plays.
    assert data["sounds"][0] == {"id": "niche-voice", "position": [-5.5, 1.5, 0.0], "kind": "voice"}
    # Then the qanat in the hammam, then the ambience the architecture implies.
    kinds = [s["kind"] for s in data["sounds"][1:]]
    assert kinds[0] == "water" and {"fountain", "lapping", "wind", "birds"} <= set(kinds)
    assert len(acoustics["rt60_eyring_s"]) == len(acoustics["bands_hz"]) == 6
    assert len(data["columns"]) == 12 + 4 and set(data["columns"][0]) == {  # hall, hammam
        "center",
        "radius",
        "height",
        "asset",
        "base",
    }


def test_a_mesh_placed_twice_names_each_roof():
    """As space_gltf names the nodes: "<asset>#2" for the second, counting every placement."""
    layout = Layout(
        "two",
        "Two",
        rooms=(),
        objects=(
            PlacedMesh("shell", (0.0, 0.0, 0.0)),
            PlacedMesh("shell", (9.0, 0.0, 0.0), roof=("", "vault"), cutaway=False),
        ),
    )
    expected = [{"node": "shell#2", "cutaway": False}, {"node": "shell#2/vault", "cutaway": False}]
    assert layout.to_json()["roofs"] == expected
    assert to_engine(layout).to_json()["roofs"] == expected


def test_orosi_returns_meet_each_glass_outline_and_keep_passage_clear(hall):
    from persian_light.persia.glass_hall import REVEAL_DEPTH, hall_masonry

    wall = hall_masonry()
    faces = wall.vertices[wall.faces]
    normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    assert np.all(np.linalg.norm(normals, axis=1) > 1e-9)
    assert np.all(normals[:, 0] <= 0)
    assert np.allclose(np.ptp(wall.vertices[:, 0]), REVEAL_DEPTH)
    back = wall.vertices[wall.vertices[:, 0] == 6.5]
    edges = set(zip(-back[:, 1], back[:, 2], strict=True))
    for w in GLASS_HALL_PANEL.windows:
        outline = w.outline().round(6)
        outline[[0, -1], 1] = 0
        assert all(tuple(point) in edges for point in outline)
    area = hall.walkable(margin=0.05)
    assert area.contains(Point(6.25, 0))
    for z in range(-14, 15, 4):
        assert not area.contains(Point(6.25, z))


def test_wall_covers_every_vault_edge_vertex(hall):
    from persian_light.persia.vaults import build_vaults

    room = hall.room("hall")
    roof = build_vaults(room.bays)
    wall = Polygon(room.wall_outline(1))
    # Plan y is north and plan z is height. The east wall runs along north.
    for x, y, height in roof.vertices:
        if np.isclose(x, 6.5):
            assert wall.buffer(1e-6).covers(Point(y, height))
