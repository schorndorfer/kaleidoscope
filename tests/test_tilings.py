from collections import Counter

import numpy as np
import pytest
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from persian_light.core.tilings import TILINGS, archimedean, tile_region

BOUNDS = (0.0, 0.0, 12.0, 9.0)


def _edge_key(p, q, nd=6):
    a = (round(float(p[0]), nd) + 0.0, round(float(p[1]), nd) + 0.0)
    b = (round(float(q[0]), nd) + 0.0, round(float(q[1]), nd) + 0.0)
    return (a, b) if a <= b else (b, a)


@pytest.mark.parametrize("name", TILINGS)
def test_no_gaps_or_overlaps(name):
    region = box(*BOUNDS)
    pieces = [
        Polygon(t.vertices).intersection(region) for t in tile_region(archimedean(name), BOUNDS)
    ]
    total = sum(p.area for p in pieces)
    assert total == pytest.approx(region.area, rel=1e-9)  # overlaps would push this up
    assert unary_union(pieces).area == pytest.approx(region.area, rel=1e-9)  # gaps pull this down


@pytest.mark.parametrize("name", TILINGS)
def test_edge_to_edge(name):
    tiles = tile_region(archimedean(name), BOUNDS)
    counts = Counter(
        _edge_key(v[i], v[(i + 1) % len(v)])
        for t in tiles
        for v in [t.vertices]
        for i in range(len(v))
    )
    inner = box(2, 2, 10, 7)
    interior = [t for t in tiles if inner.contains(Polygon(t.vertices))]
    assert interior
    for t in interior:
        v = t.vertices
        for i in range(len(v)):
            assert counts[_edge_key(v[i], v[(i + 1) % len(v)])] == 2


@pytest.mark.parametrize("name", TILINGS)
def test_vertex_configuration(name):
    """Every interior vertex is surrounded by the polygons named in the tiling."""
    tiles = tile_region(archimedean(name), BOUNDS)
    around: dict[tuple, list[int]] = {}
    for t in tiles:
        for p in t.vertices:
            key = (round(float(p[0]), 6) + 0.0, round(float(p[1]), 6) + 0.0)
            around.setdefault(key, []).append(t.sides)
    expected = sorted(int(x) for x in name.split("."))
    inner = box(3, 3, 9, 6)
    checked = 0
    for (x, y), sides in around.items():
        if inner.contains(Polygon([(x - 1e-3, y), (x, y - 1e-3), (x + 1e-3, y), (x, y + 1e-3)])):
            assert sorted(sides) == expected
            checked += 1
    assert checked > 0


@pytest.mark.parametrize("name", TILINGS)
def test_all_edges_have_requested_length(name):
    for t in tile_region(archimedean(name, edge=2.5), (0, 0, 10, 10)):
        lengths = np.linalg.norm(np.roll(t.vertices, -1, axis=0) - t.vertices, axis=1)
        assert lengths == pytest.approx(2.5)


def test_unknown_tiling():
    with pytest.raises(ValueError, match="unknown tiling"):
        archimedean("5.5.5")
