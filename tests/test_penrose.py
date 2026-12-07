"""Penrose rhombs as a base for star patterns (pl-rgs)."""

from __future__ import annotations

import numpy as np
import pytest
from shapely.ops import unary_union

from persian_light.persia import penrose
from persian_light.persia.glass import GlassDesign, render_pattern


@pytest.fixture(scope="module")
def patch():
    return penrose.patch(8.0, 6.0)


def _angles(v: np.ndarray) -> list[int]:
    out = []
    for i in range(len(v)):
        u, w = v[i - 1] - v[i], v[(i + 1) % len(v)] - v[i]
        out.append(round(np.degrees(np.arccos(u @ w / np.linalg.norm(u) / np.linalg.norm(w)))))
    return sorted(out)


def test_rhombs_have_unit_edges_and_the_right_angles(patch):
    for t in patch:
        v = t.vertices
        assert np.allclose(np.linalg.norm(np.roll(v, -1, axis=0) - v, axis=1), 1.0)
        assert _angles(v) == ([72, 72, 108, 108] if t.kind == penrose.THICK else [36, 36, 144, 144])
        x, y = v[:, 0], v[:, 1]
        assert (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() > 0  # counter-clockwise


def test_rhombs_tile_without_gaps_or_overlaps(patch):
    polys = [t.polygon for t in patch]
    union = unary_union(polys)
    assert sum(p.area for p in polys) == pytest.approx(union.area, rel=1e-9)
    from shapely.geometry import box

    assert union.buffer(1e-6).contains(box(-8, -6, 8, 6))  # the rectangle asked for is covered


def test_thick_to_thin_tends_to_the_golden_ratio():
    """Over a large enough patch (a small one strays: 1.5 at ±8 by ±6)."""
    tiles = penrose.patch(17.0, 11.0)
    thick = sum(t.kind == penrose.THICK for t in tiles)
    thin = len(tiles) - thick
    assert thick / thin == pytest.approx(penrose.PHI, rel=0.05)


def test_sun_is_fivefold_symmetric():
    """Round the sun's centre, the patch turned by 72° lies on itself (the sun's ten
    triangles alternate mirror images, so fivefold, not tenfold)."""
    tiles = penrose.patch(5.0, 5.0)
    centres = {(round(c[0], 4), round(c[1], 4)) for c in (t.vertices.mean(axis=0) for t in tiles)}
    a = 2 * np.pi / 5
    rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    near = [t for t in tiles if np.linalg.norm(t.vertices.mean(axis=0)) < 3.0]
    for t in near:
        c = rot @ t.vertices.mean(axis=0)
        assert (round(c[0], 4), round(c[1], 4)) in centres


@pytest.mark.parametrize("angle", [30.0, 36.0, 45.0, 60.0])
def test_pieces_fill_each_rhomb(patch, angle):
    """The straps cut each rhomb into pieces that fill it: none lost where a strap's end
    sits a hair off the edge (the snap in girih.tile_regions)."""
    for t in patch[:60]:
        pieces = penrose.regions(t, angle)
        assert sum(r.polygon.area for r in pieces) == pytest.approx(t.polygon.area, rel=1e-9)
        assert len(pieces) >= 4
        assert any(r.ground for r in pieces)


def test_penrose_glass_renders():
    img = render_pattern(GlassDesign("penrose", 36, "Isfahan", star_radius_px=20), (200, 200))
    a = np.asarray(img)
    assert img.size == (200, 200) and a[..., 3].min() == 255
    assert len({tuple(p) for p in a[..., :3].reshape(-1, 3)[::37]}) > 4  # coloured, not blank
