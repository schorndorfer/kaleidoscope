import math
from collections import Counter

import numpy as np
import pytest
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from persian_light.persia.girih import (
    STRAP_ANGLE,
    TILE_ANGLES,
    GirihTile,
    GrowthFailed,
    glue,
    grow_patch,
    straps,
    tile_regions,
    tile_template,
)
from persian_light.persia.hankin import hankin

KINDS = list(TILE_ANGLES)
REGION = box(-5, -3.5, 5, 3.5)
ORDERS = [
    ("decagon", "bowtie", "hexagon", "pentagon", "rhombus"),
    ("hexagon", "bowtie", "decagon", "pentagon", "rhombus"),
]


def _key(p):
    return (round(float(p[0]), 6) + 0.0, round(float(p[1]), 6) + 0.0)


def _interior_angles(v):
    n = len(v)
    out = []
    for k in range(n):
        a, b = v[k - 1] - v[k], v[(k + 1) % n] - v[k]
        ang = math.degrees(math.atan2(b[0] * a[1] - b[1] * a[0], a @ b)) % 360
        out.append(round(ang, 6))
    return out


@pytest.mark.parametrize("kind", KINDS)
def test_tile_templates(kind):
    v = tile_template(kind)
    edges = np.linalg.norm(np.roll(v, -1, axis=0) - v, axis=1)
    assert edges == pytest.approx(1.0)
    assert _interior_angles(v) == pytest.approx(list(TILE_ANGLES[kind]))
    assert Polygon(v).is_valid and Polygon(v).exterior.is_ccw


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("other", KINDS)
def test_glue_shares_an_edge_without_overlap(kind, other):
    base = GirihTile(kind, tile_template(kind))
    p, q = base.vertices[0], base.vertices[1]
    for j in range(len(TILE_ANGLES[other])):
        t = glue(other, j, p, q)
        assert np.allclose(t.vertices[j], q) and np.allclose(
            t.vertices[(j + 1) % len(t.vertices)], p
        )
        assert base.polygon.intersection(t.polygon).area < 1e-9
        assert t.polygon.exterior.is_ccw


@pytest.mark.parametrize("kind", KINDS)
def test_straps_leave_every_midpoint_at_the_strap_angle(kind):
    v = tile_template(kind)
    segs = straps(v)
    n = len(v)
    assert len(segs) == 2 * n  # two straps per edge, every ray paired
    mids = (v + np.roll(v, -1, axis=0)) / 2
    poly = Polygon(v).buffer(1e-9)
    for k in range(n):
        e = v[(k + 1) % n] - v[k]
        from_mid = [b - a for a, b in segs if np.allclose(a, mids[k])]
        assert len(from_mid) == 2
        for d in from_mid:
            cosang = abs(np.dot(d, e)) / (np.linalg.norm(d) * np.linalg.norm(e))
            assert math.degrees(math.acos(cosang)) == pytest.approx(STRAP_ANGLE)
    for _, b in segs:
        assert poly.covers(Point(b))


@pytest.mark.parametrize("kind", ["decagon", "pentagon"])
def test_straps_match_hankin_for_regular_tiles(kind):
    v = tile_template(kind)
    star = hankin(v, STRAP_ANGLE)
    ends = {_key(b) for _, b in straps(v)}
    assert ends == {_key(p) for p in star.inner}


@pytest.mark.parametrize("kind", KINDS)
def test_regions_partition_the_tile(kind):
    t = GirihTile(kind, tile_template(kind))
    regions = tile_regions(t)
    assert sum(r.polygon.area for r in regions) == pytest.approx(t.polygon.area)
    assert unary_union([r.polygon for r in regions]).area == pytest.approx(t.polygon.area)
    assert any(r.ground for r in regions)
    assert any(not r.ground for r in regions)  # every tile encloses at least one shape


@pytest.fixture(scope="module", params=ORDERS, ids=["decagon-first", "hexagon-first"])
def patch(request):
    return grow_patch(REGION, order=request.param, center=(0.0, 0.0))


def test_patch_covers_region_without_overlap(patch):
    polys = [t.polygon for t in patch]
    union = unary_union(polys)
    assert REGION.difference(union).area < 1e-9
    assert sum(p.area for p in polys) == pytest.approx(union.area, abs=1e-9)


def test_patch_is_edge_to_edge(patch):
    edges = Counter()
    for t in patch:
        v = t.vertices
        for k in range(len(v)):
            edges[(_key(v[k]), _key(v[(k + 1) % len(v)]))] += 1
    inner = REGION.buffer(-0.5)
    for t in patch:
        if not inner.contains(t.polygon):
            continue
        v = t.vertices
        for k in range(len(v)):
            a, b = _key(v[k]), _key(v[(k + 1) % len(v)])
            assert edges[(b, a)] == 1  # the neighbour runs the same edge the other way


def test_patch_vertices_close_at_360(patch):
    total: dict = {}
    for t in patch:
        for p, ang in zip(t.vertices, TILE_ANGLES[t.kind], strict=True):
            total[_key(p)] = total.get(_key(p), 0) + ang
    inner = REGION.buffer(-1.0)
    checked = [s for (x, y), s in total.items() if inner.contains(Point(x, y))]
    assert checked and all(s == 360 for s in checked)


def test_straps_run_straight_across_tile_edges(patch):
    """At a shared edge midpoint, every strap continues straight into the neighbour."""
    dirs: dict = {}
    for t in patch:
        for a, b in straps(t.vertices):
            d = (b - a) / np.linalg.norm(b - a)
            dirs.setdefault(_key(a), []).append(d)
    inner = REGION.buffer(-1.0)
    checked = 0
    for (x, y), ds in dirs.items():
        if not inner.contains(Point(x, y)):
            continue
        assert len(ds) == 4
        for d in ds:
            assert min(np.linalg.norm(d + o) for o in ds) < 1e-9
        checked += 1
    assert checked > 10


def test_growth_budget():
    with pytest.raises(GrowthFailed):
        grow_patch(box(-20, -20, 20, 20), center=(0, 0), budget=10)
