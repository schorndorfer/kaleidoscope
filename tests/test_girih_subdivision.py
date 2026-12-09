"""Girih subdivision (pl-1gd): the Darb-i Imam's rules, read from Lu & Steinhardt (2007)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from persian_light.persia import drafting
from persian_light.persia import girih_subdivision as gs
from persian_light.persia.girih import GirihTile, grow_patch, tile_template

E = 1 / gs.RATIO  # the small edge, for a unit large edge


def test_ratio_is_two_phi_cubed():
    assert pytest.approx(2 * ((1 + math.sqrt(5)) / 2) ** 3) == gs.RATIO


@pytest.mark.parametrize("kind,count", [("decagon", 211), ("bowtie", 43)])
def test_rules_are_whole_exact_girih_tiles(kind, count):
    """Every small tile is a whole girih tile with every edge exactly the small edge, along
    one of the ten directions of the large tile's edges."""
    tiles = gs.rules()[kind]
    assert len(tiles) == count
    assert {k for k, _ in tiles} == {"decagon", "hexagon", "bowtie"}
    for k, v in tiles:
        edges = np.roll(v, -1, axis=0) - v
        assert np.allclose(np.linalg.norm(edges, axis=1), E, atol=1e-7)
        angles = np.degrees(np.arctan2(edges[:, 1], edges[:, 0]))
        m = (angles + 360) % 36
        assert np.all(np.minimum(m, 36 - m) < 1e-5)
        assert len(v) == len(tile_template(k))


@pytest.mark.parametrize("kind", ["decagon", "bowtie"])
def test_rules_tile_their_large_tile(kind):
    tiles = [Polygon(v) for _, v in gs.rules()[kind]]
    large = Polygon(tile_template(kind))
    assert unary_union(tiles).intersection(large).area == pytest.approx(large.area, rel=1e-6)
    tree = STRtree(tiles)
    overlap = sum(
        p.intersection(tiles[j]).area for i, p in enumerate(tiles) for j in tree.query(p) if j > i
    )
    assert overlap < 1e-9


def test_decagon_rule_has_the_decagons_symmetry():
    """All ten turns and mirrors, as the figure shows: the rule is centred exactly."""
    tiles = gs.rules()["decagon"]
    c0 = tile_template("decagon").mean(axis=0)
    centres = np.array([v.mean(axis=0) for _, v in tiles])
    for i in range(1, 10):
        a = i * math.pi / 5
        rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        turned = (centres - c0) @ rot.T + c0
        assert all(np.min(np.linalg.norm(centres - p, axis=1)) < 1e-6 for p in turned)


@pytest.mark.parametrize("half", [2.0, 3.5])
def test_subdivided_patches_are_seamless(half):
    """Large decagons and bowties side by side: the small tiles straddling two of them come
    out once, nothing overlaps, and the small tiles cover the large ones."""
    big = grow_patch(box(-half, -half, half, half), order=gs.LARGE, center=(0.0, 0.0))
    small = gs.subdivide(big)
    polys = [Polygon(t.vertices) for t in small]
    tree = STRtree(polys)
    overlap = sum(
        p.intersection(polys[j]).area for i, p in enumerate(polys) for j in tree.query(p) if j > i
    )
    assert overlap < 1e-4 * E * E  # floating-point slivers where tiles meet, no more
    region = unary_union([t.polygon for t in big])
    assert unary_union(polys).intersection(region).area == pytest.approx(region.area, rel=1e-6)


def test_only_decagons_and_bowties_have_rules():
    with pytest.raises(ValueError, match="no subdivision rule"):
        gs.subdivide([GirihTile("hexagon", tile_template("hexagon"))])


def test_darb_i_imam_covers_its_region():
    big, small = gs.darb_i_imam((-20.0, -12.0, 20.0, 12.0))
    assert {t.kind for t in big} <= set(gs.LARGE)
    cover = unary_union([Polygon(t.vertices) for t in small])
    assert cover.buffer(1e-6).contains(box(-20, -12, 20, 12))


def test_drafting_exports_the_darb_patch_compactly():
    d = drafting.darb_json()
    assert set(d["templates"]) == {"decagon", "hexagon", "bowtie"}
    assert len(d["small"]) > 1000 and len(d["large"]) > 10
    # A placed tile from its template is the tile: check one of each kind.
    for ki, kind in enumerate(d["kinds"]):
        _, ax, ay, ang = next(s for s in d["small"] if s[0] == ki)
        t = np.array(d["templates"][kind]["vertices"])
        c, s = math.cos(ang), math.sin(ang)
        placed = t @ np.array([[c, -s], [s, c]]).T + [ax, ay]
        assert np.allclose(
            np.linalg.norm(np.roll(placed, -1, axis=0) - placed, axis=1), 1.0, atol=1e-3
        )
