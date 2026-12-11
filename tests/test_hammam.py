import math

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from persian_light.core.space_gltf import space_scene
from persian_light.core.stairs import stair_mesh
from persian_light.persia.hammam import LEVEL, STAIR, WALL, oculus, render_oculi
from persian_light.persia.nasir_al_mulk import nasir_al_mulk
from persian_light.persia.vaults import build_vaults


@pytest.fixture(scope="module")
def complex_():
    return nasir_al_mulk(("glass-a",), ("c1", "c2", "c3"))


def test_the_stair_goes_down_from_the_vestibule_to_the_hammam(complex_):
    stair = complex_.room("stair")
    (fx, fz), (dx, dz), length = stair.stair_frame()
    heights = [
        complex_.floor_at(fx + s * dx, fz + s * dz) for s in np.linspace(0.05, length - 0.05, 60)
    ]
    assert heights[0] == pytest.approx(LEVEL) and heights[-1] == pytest.approx(0.0)
    assert all(b >= a for a, b in zip(heights, heights[1:], strict=False))  # always climbing
    assert max(np.diff(heights)) < 0.2  # a ramp under the eye, no jumps
    # Either side of each door the floors meet.
    vestibule, hammam = complex_.room("vestibule"), complex_.room("hammam")
    assert vestibule.floor_at(fx - (length + 0.1) * dx, fz) == stair.floor_at(fx + length * dx, fz)
    assert hammam.floor_at(fx + 0.1, fz) == stair.floor_at(fx, fz) == LEVEL


def test_the_flight_has_even_steps_and_the_walls_reach_its_soffit(complex_):
    stair = complex_.room("stair")
    mesh = stair_mesh(stair)
    parts = np.array(mesh.face_parts)
    treads = np.unique(mesh.vertices[mesh.faces[parts == "tread"]][..., 2].round(6))
    assert len(treads) == STAIR.risers
    assert np.allclose(np.diff(treads), STAIR.rise / STAIR.risers)
    assert treads[-1] == pytest.approx(LEVEL + STAIR.rise)
    # The side walls' tops follow the soffit: headroom above the walking line everywhere.
    soffit = mesh.vertices[mesh.faces[parts == "soffit"]].reshape(-1, 3)
    (_, fz), _, _ = stair.stair_frame()
    for x, _, y in soffit:
        assert y - stair.floor_at(x, fz) == pytest.approx(STAIR.headroom)
    side = stair.wall_outline(0)  # the south wall, along the flight
    assert max(y for _, y in side) == pytest.approx(STAIR.rise + STAIR.headroom)
    assert min(y for _, y in side if y > 0) == pytest.approx(STAIR.headroom)


def test_an_oculus_is_cut_at_every_crown_under_the_skylights_glass(complex_):
    hammam = complex_.room("hammam")
    grid, sky = hammam.bays, hammam.skylight
    assert grid is not None and sky is not None
    assert len(sky.oculi) == len(grid.bays()) == 9
    assert sky.height == pytest.approx(grid.crown())
    for ring, (x0, x1, z0, z1) in zip(sky.oculi, grid.bays(), strict=True):
        assert Polygon(ring).centroid.distance(Point((x0 + x1) / 2, (z0 + z1) / 2)) < 1e-6

    mesh = build_vaults(grid, oculus=oculus(), spokes=128)
    parts = np.array(mesh.face_parts)
    v = mesh.vertices[np.unique(mesh.faces[parts == "vault"])]
    world = np.column_stack([v[:, 0], v[:, 2], -v[:, 1]])  # plan (x, −z, h) → (x, y, z)
    rims = world[np.isclose(world[:, 1], sky.height)]
    stars = [Polygon(r) for r in sky.oculi]
    # The hole's edge lies on the star, at the glass's height...
    assert len(np.unique(rims.round(9), axis=0)) == 9 * 128  # each ring closes on itself
    for x, _, z in rims:
        assert min(s.exterior.distance(Point(x, z)) for s in stars) < 1e-6
    # ...and no vault covers the glass.
    tri = mesh.vertices[mesh.faces[parts == "vault"]]
    centres = tri.mean(axis=1)
    for cx, cz in zip(centres[:, 0], -centres[:, 1], strict=True):
        assert not any(s.contains(Point(cx, cz)) for s in stars)


def test_the_skylight_glass_is_the_oculi_and_clear_elsewhere(complex_):
    hammam = complex_.room("hammam")
    img = np.asarray(render_oculi(hammam, px_per_m=50, supersample=1))
    x0, z0, x1, z1 = hammam.polygon.bounds
    assert img.shape[:2] == (round((z1 - z0) * 50), round((x1 - x0) * 50))

    def alpha(x: float, z: float) -> int:
        return int(img[int((z1 - z) * 50), int((x - x0) * 50), 3])

    for ring in hammam.skylight.oculi:
        c = Polygon(ring).centroid
        assert alpha(c.x, c.y) == 255
        assert alpha(c.x + 0.6, c.y) == 0


def test_the_qanat_runs_in_from_the_north_wall_to_the_pool(complex_):
    hammam = complex_.room("hammam")
    water = [p for p in complex_.pools if p.base == LEVEL and hammam.polygon.covers(p.footprint)]
    assert len(water) == 2  # (the cold hall has its own)
    pool, channel = water
    for p in water:
        assert hammam.polygon.covers(p.footprint)
    _, _, _, north = hammam.polygon.bounds
    assert channel.footprint.bounds[3] == pytest.approx(north)
    assert channel.footprint.bounds[1] == pytest.approx(pool.footprint.bounds[3])
    assert all(
        c.base == LEVEL for c in complex_.all_columns() if hammam.polygon.contains(Point(c.center))
    )


def test_you_can_walk_down_into_the_hammam(complex_):
    walkable = complex_.walkable()
    views = {v.id: v for v in complex_.views}
    for vid in ("stair", "hammam", "oculi"):
        assert walkable.contains(Point(views[vid].eye[0], views[vid].eye[2])), vid
    for vid in ("hammam", "oculi"):
        assert complex_.floor_at(views[vid].eye[0], views[vid].eye[2]) == LEVEL


def test_the_layout_and_space_gltf_carry_the_levels(complex_):
    rooms = {r["id"]: r for r in complex_.to_json()["rooms"]}
    assert rooms["hammam"]["level"] == rooms["stair"]["level"] == LEVEL
    assert rooms["stair"]["stair"]["rise"] == STAIR.rise
    sky = rooms["hammam"]["skylight"]
    assert sky["plane"]["origin"][1] == pytest.approx(
        LEVEL + complex_.room("hammam").skylight.height
    )
    assert sky["plane"]["normal"] == [0.0, -1.0, 0.0]  # facing down into the hall
    scene = space_scene(complex_, {}, {})
    floor = scene.geometry["hammam/floor"]
    assert np.allclose(floor.vertices[:, 1], LEVEL)


def test_the_way_in_bends_through_a_cold_hall(complex_):
    """Stair, cold hall (sarbineh), a passage that turns twice (dalan), hot hall (pl-z4b):
    from the stair's foot you can't see into the hot hall."""
    stair, cold, passage, hot = (complex_.room(r) for r in ("stair", "sarbineh", "dalan", "hammam"))
    doors = {
        r.id: {o.to for os in r.openings.values() for o in os} for r in (stair, cold, passage, hot)
    }
    assert doors["stair"] == {"stair-sarbineh", "vestibule"}
    assert doors["sarbineh"] == {"stair-sarbineh", "sarbineh-dalan"}
    assert doors["dalan"] == {"sarbineh-dalan", "dalan-hammam"}
    assert doors["hammam"] == {"dalan-hammam"}

    # The passage is entered and left at opposite ends, on opposite walls: two turns.
    def centre(room, wall):
        (o,) = room.openings[wall]
        xs = [x for ring in o.outlines for x, _ in ring]
        plane = room.wall_plane(wall)
        return plane.to_world((min(xs) + max(xs)) / 2, 0.0)

    enter, leave = centre(passage, 3), centre(passage, 1)
    assert abs(leave[2] - enter[2]) > 4.0  # metres apart along the passage
    assert centre(cold, 3)[2] == pytest.approx(stair.polygon.centroid.y)  # the stair's axis
    assert abs(centre(cold, 1)[2] - centre(cold, 3)[2]) > 1.0  # but not straight on through


def test_the_cold_hall_is_domed_with_an_eye_and_a_pool(complex_):
    cold = complex_.room("sarbineh")
    assert cold.dome is not None and cold.dome.oculus > 0
    assert cold.skylight is not None and cold.skylight.height == pytest.approx(cold.dome.oculus_rim)
    (ring,) = cold.skylight.oculi
    r = max(math.hypot(x - cold.dome.center[0], z - cold.dome.center[1]) for x, z in ring)
    assert r == pytest.approx(cold.dome.oculus, abs=1e-6)  # the glass fills the eye
    assert any(cold.polygon.covers(p.footprint) for p in complex_.pools)


def test_the_doors_between_its_rooms_go_through_thick_walls(complex_):
    """pl-se8: each door is a passage through a wall WALL thick, lined (no sheet cut-outs)."""
    rooms = [complex_.room(r) for r in ("stair", "sarbineh", "dalan", "hammam")]
    for a, b in zip(rooms, rooms[1:], strict=False):
        gap = b.polygon.bounds[0] - a.polygon.bounds[2]
        assert gap == pytest.approx(WALL)
        way = complex_.room(f"{a.id}-{b.id}")
        assert way.shell and way.level == LEVEL
        x0, _, x1, _ = way.polygon.bounds
        assert (x0, x1) == pytest.approx((a.polygon.bounds[2], b.polygon.bounds[0]))
        leads = {o.to for os in way.openings.values() for o in os}
        assert leads == {a.id, b.id}
    assert sum(o.asset == "hammam-passage" for o in complex_.objects) == 3


def test_lamps_hang_in_both_halls_clear_of_the_skylights(complex_):
    """pl-g4d: lit at night like the rooms above; none under an oculus, whose light they'd block."""
    cold, hot = complex_.room("sarbineh"), complex_.room("hammam")
    by_room = {r.id: [lamp for lamp in complex_.lamps if lamp.room == r.id] for r in (cold, hot)}
    assert len(by_room["sarbineh"]) == 2 and len(by_room["hammam"]) == 4
    for room_id, hung in by_room.items():
        room = complex_.room(room_id)
        for lamp in hung:
            x, y, z = lamp.flame
            assert room.polygon.contains(Point(x, z))
            assert LEVEL + 2.4 < y < LEVEL + 3.2
            for ring in room.skylight.oculi:
                assert not Polygon(ring).buffer(0.3).contains(Point(x, z))


def test_the_halls_walls_are_patterned(complex_):
    assert complex_.room("sarbineh").wall_texture == "hammam-cold-wall"
    assert complex_.room("hammam").wall_texture == "hammam-hot-wall"
