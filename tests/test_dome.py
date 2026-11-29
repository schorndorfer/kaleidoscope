import math

import numpy as np
import pytest
from shapely.geometry import Polygon

from persian_light.core.dome import Dome
from persian_light.core.layout import Room
from persian_light.persia.dome import GORES, build_dome, drum_windows
from persian_light.persia.glass import GlassDesign, render_glass
from persian_light.persia.nasir_al_mulk import DOME, nasir_al_mulk

A = 5.0
DOME_ = Dome((0.0, 0.0), A, spring=4.0, drum_height=2.4, windows=drum_windows(A))


def test_one_sphere_gives_wall_arches_pendentives_and_the_drums_seat():
    # On a wall's line the pendentive sphere meets the wall's semicircular top exactly.
    for offset in np.linspace(-A, A, 11):
        assert DOME_.pendentive_height(offset, A) == pytest.approx(DOME_.wall_arch(offset))
    # The arches' crowns, and the whole circle of radius a, are at the drum's foot.
    assert DOME_.wall_arch(0.0) == pytest.approx(DOME_.drum_foot)
    for t in np.linspace(0, 2 * math.pi, 9):
        x, z = A * math.cos(t), A * math.sin(t)
        assert DOME_.pendentive_height(x, z) == pytest.approx(DOME_.drum_foot)
    # The corners spring from the springing line.
    assert DOME_.pendentive_height(A, A) == pytest.approx(DOME_.spring)
    assert DOME_.crown == pytest.approx(4.0 + 5.0 + 2.4 + 5.0)


def test_drum_windows_sit_in_equal_bays_inside_the_drum():
    windows = DOME_.windows
    assert len(windows) == 16
    polys = [Polygon(w.outline()) for w in windows]
    for p in polys:
        x0, y0, x1, y1 = p.bounds
        assert 0 < x0 < x1 < DOME_.circumference and 0 < y0 < y1 < DOME_.drum_height
    for a, b in zip(polys, polys[1:], strict=False):
        assert a.distance(b) > 0.5  # piers between them
    gaps = np.diff([w.center_x for w in windows])
    assert np.allclose(gaps, DOME_.circumference / 16)


def test_dome_mesh_looks_into_the_room_and_stays_inside_it():
    mesh = build_dome(DOME_, n=32)
    assert set(mesh.face_parts) == {"pendentive", "drum", "dome"}
    v = mesh.vertices  # plan coordinates: (x, −z, height)
    assert np.abs(v[:, 0]).max() <= A + 1e-6 and np.abs(v[:, 1]).max() <= A + 1e-6
    assert v[:, 2].min() >= DOME_.spring - 1e-6 and v[:, 2].max() <= DOME_.crown + 1e-6
    tri = v[mesh.faces]
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    centroids = tri.mean(axis=1)
    toward_axis = -centroids.copy()
    toward_axis[:, 2] = DOME_.drum_top - centroids[:, 2]
    facing_in = (np.einsum("ij,ij->i", normals, toward_axis) > 0).mean()
    assert facing_in > 0.98


def test_drum_has_holes_where_the_windows_are():
    mesh = build_dome(DOME_, n=32)
    parts = np.array(mesh.face_parts)
    tri = mesh.vertices[mesh.faces[parts == "drum"]]
    # Unrolled area of the drum's wall: the drum less its windows.
    area = 0.0
    for a, b, c in tri:
        area += 0.5 * np.linalg.norm(np.cross(b - a, c - a))
    windows = sum(Polygon(w.outline()).area for w in DOME_.windows)
    wall = DOME_.circumference * DOME_.drum_height
    assert area == pytest.approx(wall - windows, rel=0.01)


def test_dome_uvs_wrap_in_whole_gores():
    mesh = build_dome(DOME_, n=32)
    parts = np.array(mesh.face_parts)
    uv = mesh.uvs[np.unique(mesh.faces[parts == "dome"])]
    assert uv[:, 0].min() == pytest.approx(0.0) and uv[:, 0].max() == pytest.approx(GORES)


def test_drum_glass_is_the_drum_unrolled():
    design = GlassDesign("4.8.8", 62, "Kashan")
    img = np.asarray(render_glass(DOME_.panel(px_per_m=40), design, supersample=1))
    assert img.shape[1] == round(DOME_.circumference * 40)
    alpha = img[..., 3]
    assert 0.1 < (alpha > 0).mean() < 0.6  # glass in the windows, clear between them


def test_domed_walls_rise_to_a_semicircle_and_are_triangulated_without_gaps():
    layout = nasir_al_mulk(("g",), ("a", "b", "c"), ("d",))
    room = layout.room("dome")
    outline = Polygon(room.wall_outline(0))
    assert outline.bounds[3] == pytest.approx(DOME.drum_foot + 0.1)  # arch crown, lapped
    for r, data in zip(layout.rooms, layout.to_json()["rooms"], strict=True):
        assert isinstance(r, Room)
        for i, wall in enumerate(data["walls"]):
            verts = np.array(wall["mesh"]["vertices"])
            area = 0.0
            for a, b, c in wall["mesh"]["triangles"]:
                (ux, uy), (vx, vy) = verts[b] - verts[a], verts[c] - verts[a]
                area += 0.5 * abs(ux * vy - uy * vx)
            expected = Polygon(r.wall_outline(i)).area - sum(
                o.polygon.area for o in r.openings.get(i, ())
            )
            assert area == pytest.approx(expected, rel=1e-3), (r.id, i)
