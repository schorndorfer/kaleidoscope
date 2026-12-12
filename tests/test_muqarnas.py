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
    mean_value,
    plan_cells,
    rings,
)
from persian_light.persia.svg import muqarnas_plan_svg

SPEC = MuqarnasSpec()
# Ring plans exercising every cell shape: turned rings give triangles, aligned rings give
# squares, halving the segments gives inverted jugs, doubling them gives jugs.
MIXED = MuqarnasSpec(
    tiers=6, ring_plan=((16, 0), (16, 0.5), (16, 0), (8, 0), (8, 0), (8, 0.5), (8, 0))
)
JUGS = MuqarnasSpec(tiers=3, ring_plan=((6, 0), (12, 0), (12, 0), (6, 0)))
SPECS = [
    SPEC,
    MuqarnasSpec(tiers=4, segments=5),
    MuqarnasSpec(tiers=7, segments=12, radius=3),
    MIXED,
    JUGS,
]


@pytest.mark.parametrize("spec", SPECS[:3])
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
        k = len(c.plan)
        for a, b in ((i, (i + 1) % k) for i in range(k)):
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


def test_ring_alignment_decides_the_cell_shapes():
    kinds = {}
    for c in plan_cells(MIXED):
        kinds.setdefault(c.tier, set()).add(c.kind)
    assert kinds == {
        0: {"hanging", "standing"},
        1: {"hanging", "standing"},
        2: {"inverted jug"},  # 16 → 8 segments
        3: {"square"},  # 8 → 8, aligned
        4: {"hanging", "standing"},
        5: {"hanging", "standing"},
    }
    assert {c.kind for c in plan_cells(JUGS) if c.tier == 0} == {"jug"}  # 6 → 12
    assert {c.kind for c in plan_cells(JUGS) if c.tier == 1} == {"square"}  # 12 → 12, aligned
    assert {c.kind for c in plan_cells(JUGS) if c.tier == 2} == {"inverted jug"}  # 12 → 6
    assert {(int(sum(c.levels == 0)), int(sum(c.levels == 1))) for c in plan_cells(JUGS)} >= {
        (2, 3),
        (2, 2),
    }


@pytest.mark.parametrize("spec", SPECS)
def test_cells_are_simple_and_nearly_convex(spec):
    for c in plan_cells(spec):
        poly = Polygon(c.plan)
        assert poly.is_valid and poly.area > 0
        # Jugs have one slightly reflex corner (the inner ring bows toward the outer one);
        # everything else is convex.
        assert poly.convex_hull.area <= poly.area * (1.06 if c.kind == "jug" else 1 + 1e-9)


@pytest.mark.parametrize(
    "polygon",
    [
        [[0, 0], [2, 0], [2.5, 1.2], [1, 2], [-0.4, 1.1]],  # convex
        [[0, 0], [2, 0], [2.5, 1.2], [1, 0.6], [-0.4, 1.1]],  # one reflex corner
    ],
)
def test_mean_value_coordinates(polygon):
    pentagon = np.array(polygon, dtype=float)
    pts = np.array([[1, 0.3], [0.5, 0.3], [1.8, 0.5], [1.0, 0.0], [2.25, 0.6], [2, 0]])
    lam = mean_value(pentagon, pts)
    assert np.allclose(lam.sum(axis=1), 1)
    assert np.allclose(lam @ pentagon, pts)  # reproduces linear functions, so x and y
    # On an edge only its two corners count, in proportion.
    assert np.allclose(lam[3], [0.5, 0.5, 0, 0, 0])
    assert np.allclose(lam[4], [0, 0.5, 0.5, 0, 0])
    assert np.allclose(lam[5], [0, 1, 0, 0, 0])


def test_square_cells_are_hollowed_so_neighbours_meet_in_a_ridge():
    squares = [c for c in plan_cells(MIXED) if c.kind == "square"]
    a, b = squares[3], squares[4]
    shared = [p for p in a.plan if any(np.allclose(p, q) for q in b.plan)]
    assert len(shared) == 2  # neighbours along the ring
    mid_edge = (shared[0] + shared[1]) / 2
    za = cell_height(MIXED, a, a.plan.mean(axis=0)[None])[0]
    z_edge = cell_height(MIXED, a, mid_edge[None])[0]
    # Each cell's middle is higher than its shared side at the same rise: a ridge between.
    lo, hi = band_heights(MIXED, a.tier)
    assert za > z_edge and lo <= z_edge <= za <= hi


@pytest.mark.parametrize("spec", [MIXED, JUGS])
def test_mixed_hoods_mesh_cleanly(spec):
    m = build_mesh(spec)
    n, _ = _normals(m)
    hood = np.array(m.face_parts) == "hood"
    assert np.all(np.linalg.norm(n, axis=1) > 1e-10)
    assert np.all(n[hood, 2] <= 1e-12)  # every cell faces down
    assert m.vertices[:, 2].max() == pytest.approx(spec.crown_height)


def test_ring_plan_is_validated():
    with pytest.raises(ValueError, match="tiers \\+ 1"):
        MuqarnasSpec(tiers=2, ring_plan=((8, 0), (8, 0.5)))
    with pytest.raises(ValueError, match="turn"):
        MuqarnasSpec(tiers=1, ring_plan=((8, 0), (8, 0.25)))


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


def test_hood_edges_meet_the_risers_without_t_junctions():
    mesh = build_mesh(SPEC)
    surface = trimesh.Trimesh(mesh.vertices.round(6), mesh.faces)
    edges, counts = np.unique(surface.edges_sorted, axis=0, return_counts=True)
    # Only the mouth and bottom of the niche are open.
    for edge in surface.vertices[edges[counts == 1]]:
        assert np.allclose(edge[:, 1], 0) or np.allclose(edge[:, 2], 0)
