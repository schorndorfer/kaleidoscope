import math
import xml.etree.ElementTree as ET

import numpy as np
import pytest
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union

from persian_light.core.gltf import PLAN_TO_GLTF, write_glb
from persian_light.persia.muqarnas import (
    MuqarnasSpec,
    band_heights,
    build_mesh,
    cell_height,
    plan_cells,
    rings,
)
from persian_light.persia.svg import muqarnas_plan_svg

SPEC = MuqarnasSpec()
SPECS = [SPEC, MuqarnasSpec(tiers=4, segments=5), MuqarnasSpec(tiers=7, segments=12, radius=3)]


@pytest.mark.parametrize("spec", SPECS)
def test_rings_shrink_and_alternate(spec):
    rs = rings(spec)
    assert len(rs) == spec.tiers + 1
    assert all(a.radius > b.radius for a, b in zip(rs, rs[1:], strict=False))
    for ring in rs:
        assert ring.angles[0] == pytest.approx(math.pi)
        assert ring.angles[-1] == pytest.approx(2 * math.pi)
        assert np.all(np.diff(ring.angles) > 0)
    # odd rings sit over the joints of even rings
    even, odd = rs[0].angles, rs[1].angles[1:-1]
    assert np.allclose(odd, (even[:-1] + even[1:]) / 2)


def _half_ring_polygon(ring):
    return Polygon([*ring.points, (0.0, 0.0)])


@pytest.mark.parametrize("spec", SPECS)
def test_cells_tile_each_band_exactly(spec):
    rs = rings(spec)
    cells = plan_cells(spec)
    for tier in range(spec.tiers):
        band = _half_ring_polygon(rs[tier]).difference(_half_ring_polygon(rs[tier + 1]))
        polys = [Polygon(c.plan) for c in cells if c.tier == tier]
        assert sum(p.area for p in polys) == pytest.approx(band.area, rel=1e-9)
        assert unary_union(polys).area == pytest.approx(band.area, rel=1e-9)


@pytest.mark.parametrize("spec", SPECS)
def test_heights_match_along_shared_cell_edges(spec):
    cells = plan_cells(spec)
    edges = {}
    for c in cells:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            ends = sorted((tuple(np.round(c.plan[a], 9)), tuple(np.round(c.plan[b], 9))))
            key = (c.tier, *ends)  # edges along a ring separate tiers: the riser goes there
            edges.setdefault(key, []).append((c, c.plan[a], c.plan[b]))
    shared = [v for v in edges.values() if len(v) == 2]
    assert shared
    t = np.linspace(0, 1, 7)[:, None]
    for (c1, a, b), (c2, _, _) in shared:
        pts = a + t * (b - a)
        assert np.allclose(cell_height(spec, c1, pts), cell_height(spec, c2, pts), atol=1e-9)


@pytest.mark.parametrize("spec", SPECS)
def test_cell_heights_stay_within_their_tier(spec):
    for c in plan_cells(spec):
        lo, hi = band_heights(spec, c.tier)
        z = cell_height(spec, c, c.plan)
        assert np.all(z >= lo - 1e-12) and np.all(z <= hi + 1e-12)


@pytest.fixture(scope="module")
def mesh():
    return build_mesh(SPEC)


def _normals(m):
    v = m.vertices[m.faces]
    return np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), v.mean(axis=1)


def test_mesh_stays_inside_the_niche(mesh):
    xy = mesh.vertices[:, :2]
    assert np.all(xy[:, 1] <= 1e-9)  # nothing in front of the opening
    assert np.all(np.hypot(xy[:, 0], xy[:, 1]) <= SPEC.radius + 1e-9)
    assert mesh.vertices[:, 2].min() == pytest.approx(0)
    assert mesh.vertices[:, 2].max() == pytest.approx(SPEC.crown_height)


def test_faces_point_toward_the_viewer(mesh):
    n, centres = _normals(mesh)
    parts = np.array(mesh.face_parts)
    down = np.isin(parts, ["hood", "crown"])
    assert np.all(n[down, 2] <= 1e-12)  # ceilings face down
    vertical = np.isin(parts, ["riser", "wall"])
    toward_axis = -centres[vertical, :2]
    assert np.all(np.einsum("ij,ij->i", n[vertical, :2], toward_axis) > 0)
    assert np.allclose(n[vertical, 2], 0, atol=1e-12)


def test_no_degenerate_faces(mesh):
    n, _ = _normals(mesh)
    assert np.all(np.linalg.norm(n, axis=1) > 1e-10)


def test_glb_roundtrip(mesh, tmp_path):
    path = tmp_path / "niche.glb"
    write_glb(mesh, path)
    loaded = trimesh.load(path, force="mesh", process=False)
    assert len(loaded.faces) == len(mesh.faces)
    # glTF is y up: the crown is the highest point
    assert loaded.bounds[1][1] == pytest.approx(SPEC.crown_height)
    # opening faces glTF -z, so the niche itself lies at z >= 0
    assert loaded.bounds[0][2] >= -1e-9
    assert np.linalg.det(PLAN_TO_GLTF) == pytest.approx(1.0)  # a rotation, no mirror


def test_plan_svg(tmp_path):
    root = ET.fromstring(muqarnas_plan_svg(SPEC))
    ids = {g.get("id") for g in root}
    assert {"cells", "edges", "rings"} <= ids
