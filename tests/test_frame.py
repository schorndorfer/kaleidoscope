"""From the authored map into the renderers' right-handed frame (pl-5xc): an exact reflection
z → −z, with every wall's frame kept right-handed."""

import math

import numpy as np
import pytest
from shapely.affinity import scale
from shapely.geometry import Polygon

from persian_light.core.frame import engine_mesh, engine_panel, engine_vector, to_engine
from persian_light.core.gltf import PLAN_TO_GLTF
from persian_light.core.layout import Layout
from persian_light.core.panels import GlassPanel
from persian_light.persia import first_playable as fp
from persian_light.persia.build import _layout
from persian_light.persia.columns import ColumnSpec, build_column

S = np.diag([1.0, 1.0, -1.0])


@pytest.fixture(scope="module", params=["connected", "first-playable"])
def pair(request) -> tuple[Layout, Layout]:
    base = _layout()
    authored = base if request.param == "connected" else fp.first_playable(base)
    return authored, to_engine(authored)


def _wall_index(room, j):
    n = len(room.floor)
    return (n - 2 - j) % n


def test_walls_openings_and_panels_land_on_their_reflections(pair):
    authored, engine = pair
    for old, new in zip(authored.rooms, engine.rooms, strict=True):
        assert new.id == old.id
        for j in range(len(new.floor)):
            k = _wall_index(new, j)
            p_old, p_new = old.wall_plane(k), new.wall_plane(j)
            # Right-handed, and still facing into the room: the normal is the reflected one.
            assert np.allclose(p_new.normal, S @ np.array(p_old.normal))
            assert np.allclose(p_new.origin, S @ np.array(p_old.origin))
            assert new.wall_length(j) == pytest.approx(old.wall_length(k))
            olds, news = old.openings.get(k, ()), new.openings.get(j, ())
            assert [o.id for o in olds] == [o.id for o in news]
            for a, b in zip(olds, news, strict=True):
                for ra, rb in zip(a.outlines, b.outlines, strict=True):
                    wa = {tuple(np.round(S @ p_old.to_world(*q), 6)) for q in ra}
                    wb = {tuple(np.round(p_new.to_world(*q), 6)) for q in rb}
                    assert wa == wb, (old.id, a.id)
                if a.panel is not None:
                    pa, pb = a.panel, b.panel
                    corners_a = {tuple(np.round(S @ p_old.to_world(x, y), 6))
                                 for x in (pa.x0, pa.x1) for y in (pa.y0, pa.y1)}  # fmt: skip
                    corners_b = {tuple(np.round(p_new.to_world(x, y), 6))
                                 for x in (pb.x0, pb.x1) for y in (pb.y0, pb.y1)}  # fmt: skip
                    assert corners_a == corners_b
                    for wa, wb in zip(pa.windows, pb.windows, strict=True):
                        ca = S @ p_old.to_world(wa.center_x, wa.bottom)
                        assert np.allclose(ca, p_new.to_world(wb.center_x, wb.bottom))
        assert set(new.plain_walls) == {
            j for j in range(len(new.floor)) if _wall_index(new, j) in old.plain_walls
        }


def test_rooms_floors_and_walkable_area_reflect(pair):
    authored, engine = pair
    for old, new in zip(authored.rooms, engine.rooms, strict=True):
        mirrored = scale(old.polygon, 1.0, -1.0, origin=(0, 0))
        assert new.polygon.symmetric_difference(mirrored).area < 1e-9
        if old.dome is not None:
            a, b = old.dome, new.dome
            for wa, wb in zip(a.windows, b.windows, strict=True):
                ta, tb = wa.center_x / a.half, wb.center_x / b.half  # angle round the drum
                assert np.allclose(
                    [math.cos(ta), -math.sin(ta)], [math.cos(tb), math.sin(tb)], atol=1e-9
                )
        if old.stair is not None:
            (fa, da, la), (fb, db, lb) = old.stair_frame(), new.stair_frame()
            assert np.allclose([fa[0], -fa[1], da[0], -da[1]], [*fb, *db]) and la == lb
    walk_a = scale(authored.walkable(), 1.0, -1.0, origin=(0, 0))
    assert engine.walkable().symmetric_difference(walk_a).area < 1e-6


def test_everything_placed_reflects(pair):
    authored, engine = pair
    for a, b in zip(authored.objects, engine.objects, strict=True):
        assert b.position == engine_vector(a.position) and b.rotation_y == -a.rotation_y
    for a, b in zip(authored.views, engine.views, strict=True):
        assert b.eye == engine_vector(a.eye) and b.target == engine_vector(a.target)
    for group in ("columns", "carpets", "pools", "beds", "trees"):
        for a, b in zip(getattr(authored, group), getattr(engine, group), strict=True):
            assert b.center == (a.center[0], -a.center[1])
    for a, b in zip(authored.sounds, engine.sounds, strict=True):
        assert b.position == engine_vector(a.position)

    def boxes(solids, flip):
        return sorted(
            tuple(
                round(v, 6) + 0.0
                for v in (s.x0, s.x1, s.y0, s.y1, *((-s.z1, -s.z0) if flip else (s.z0, s.z1)))
            )
            for s in solids
        )

    assert boxes(engine.massing(), False) == boxes(authored.massing(), True)


def test_the_glass_hall_stands_west_of_the_court_on_your_left_facing_north():
    """At Nasir al-Mulk the winter hall lies west of the court: walking north along the pool
    (toward the vestibule) it is on your left. In a right-handed frame with y up, facing f,
    your right is f × up."""
    engine = to_engine(_layout())
    pool = engine.pools[0].center
    hall = engine.room("hall").polygon.centroid
    vestibule = engine.room("vestibule").polygon.centroid
    facing = np.array([vestibule.x - pool[0], 0.0, vestibule.y - pool[1]])
    facing /= np.linalg.norm(facing)
    assert facing[2] < -0.9  # north is −z
    right = np.cross(facing, [0.0, 1.0, 0.0])
    assert np.dot([hall.x - pool[0], 0.0, hall.y - pool[1]], right) < 0


def test_engine_json_and_once_only():
    engine = to_engine(_layout())
    assert engine.to_json()["axes"].startswith("y up, x east, z south")
    with pytest.raises(ValueError):
        to_engine(engine)


def test_a_placed_mesh_lands_on_its_reflection():
    """Reflecting the mesh in its own frame and turning it by −θ: S·Rot(θ)·M."""
    mesh = build_column(ColumnSpec(height=3.0, radius=0.3))
    theta = math.radians(35.0)
    rot = np.array([[math.cos(theta), 0, math.sin(theta)], [0, 1, 0],
                    [-math.sin(theta), 0, math.cos(theta)]])  # fmt: skip
    rot_back = rot.T  # −θ about y
    before = (mesh.vertices @ PLAN_TO_GLTF.T) @ rot.T @ S
    after = (engine_mesh(mesh).vertices @ PLAN_TO_GLTF.T) @ rot_back.T
    assert np.allclose(before, after)

    # and its faces still face out: the reflected face normals
    def normals(v, f):
        t = v[f]
        return np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])

    na = normals(mesh.vertices @ PLAN_TO_GLTF.T, mesh.faces) @ S
    nb = normals(engine_mesh(mesh).vertices @ PLAN_TO_GLTF.T, engine_mesh(mesh).faces)
    assert np.allclose(na, nb)


def test_the_puzzle_carries_over():
    """A shard's floor point maps back into the arch, in the engine frame, to the reflection
    of where it mapped as authored; the inscription's frame keeps its handedness."""
    authored = fp.first_playable(_layout())
    a, e = fp.puzzle_json(authored), fp.engine_puzzle_json(authored)

    def back(s, x, z):
        c, sn = math.cos(-s["angle"]), math.sin(-s["angle"])
        dx, dz = x - s["floor"][0], z - s["floor"][1]
        return (s["window"][0] + c * dx - sn * dz, s["window"][1] + sn * dx + c * dz)

    for sa, se in zip(a["shards"], e["shards"], strict=True):
        for x, z in sa["ring"]:
            wx, wy = back(sa, x, z)
            ex, ey = back(se, x, -z)
            assert (ex, ey) == pytest.approx((-wx, wy), abs=1e-9)
    ia, ie = a["inscription"], e["inscription"]
    up = [0.0, 1.0, 0.0]
    assert np.dot(np.cross(ia["u"], up), ia["normal"]) == pytest.approx(
        np.dot(np.cross(ie["u"], up), ie["normal"])
    )
    assert e["floor"]["rect"][2] < e["floor"]["rect"][3]


def test_a_window_of_any_shape_is_mirrored():
    """Not only arches: here a triangle leaning one way (pl-8xw.8)."""

    class Lean:
        def outline(self, segments=32):
            return np.array([(0.0, 0.0), (2.0, 0.0), (2.0, 1.0)])

        def polygon(self, segments=32):
            return Polygon(self.outline())

    (window,) = engine_panel(GlassPanel(0.0, 3.0, 0.0, 1.0, (Lean(),))).windows
    assert window.polygon().equals(Polygon([(0, 0), (-2, 0), (-2, 1)]))
    assert Polygon(window.outline()).exterior.is_ccw
