import math

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from persian_light.core.geometry import regular_polygon
from persian_light.persia.hankin import hankin

SIDES = [3, 4, 6, 8, 12]
ANGLES = [5, 20, 35, 50, 62, 75, 85]


@pytest.mark.parametrize("n", SIDES)
@pytest.mark.parametrize("angle", ANGLES)
def test_star_shape_and_containment(n, angle):
    poly = regular_polygon((0.3, -1.2), n, 2.0, 0.4)
    star = hankin(poly, angle)
    assert star.outline.shape == (2 * n, 2)
    region = Polygon(poly).buffer(1e-9)
    for p in star.inner:
        assert region.covers(Point(p))


@pytest.mark.parametrize("n", SIDES)
def test_n_fold_symmetry(n):
    c = np.array([1.0, 2.0])
    star = hankin(regular_polygon(c, n, 1.5, 0.1), 62)
    a = 2 * math.pi / n
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    rotated = (star.inner - c) @ rot.T + c
    assert np.allclose(rotated, np.roll(star.inner, -1, axis=0))


@pytest.mark.parametrize("n", SIDES)
def test_inner_points_lie_on_vertex_bisectors(n):
    poly = regular_polygon((0, 0), n, 1.0)
    star = hankin(poly, 40)
    for i, p in enumerate(star.inner):
        v = poly[(i + 1) % n]
        assert abs(v[0] * p[1] - v[1] * p[0]) < 1e-9  # collinear with centre and vertex i+1


@pytest.mark.parametrize("n", SIDES)
def test_collinear_angle_uses_continuous_limit(n):
    """At 90° − 180°/n adjacent rays coincide; result must match nearby angles."""
    poly = regular_polygon((0, 0), n, 1.0)
    special = 90 - 180 / n
    at = hankin(poly, special).inner
    near = (hankin(poly, special - 1e-4).inner + hankin(poly, special + 1e-4).inner) / 2
    assert np.all(np.isfinite(at))
    assert np.allclose(at, near, atol=1e-4)


def test_rays_approach_centre_near_ninety():
    poly = regular_polygon((5, 5), 8, 1.0)
    assert np.allclose(hankin(poly, 89.999).inner, [5, 5], atol=1e-3)


def test_irregular_convex_polygon_gives_finite_star():
    # Containment is only guaranteed for regular polygons; irregular tiles (girih, later)
    # need Kaplan's ray-length rules, so here we only check the construction runs.
    poly = np.array([[0, 0], [4, 0], [5, 2], [1, 3]], dtype=float)
    star = hankin(poly, 60)
    assert star.outline.shape == (8, 2)
    assert np.all(np.isfinite(star.outline))


@pytest.mark.parametrize("bad", [0, 90, -5, 120])
def test_rejects_bad_angles(bad):
    with pytest.raises(ValueError):
        hankin(regular_polygon((0, 0), 4, 1), bad)


def test_segments_give_the_regular_star_exactly():
    """For a regular polygon the general pairing is Hankin's corner pairing, at any angle,
    the collinear special angle included (each corner's rays meeting on its bisector)."""
    import numpy as np

    from persian_light.core.geometry import regular_polygon
    from persian_light.persia.hankin import hankin, hankin_segments

    def unordered(segs):
        return sorted(
            tuple(sorted((tuple(np.round(a, 6)), tuple(np.round(b, 6))))) for a, b in segs
        )

    for n in (4, 6, 8, 10, 12):
        v = regular_polygon((0, 0), n, 1.0)
        for angle in (30, 50, 70, 90 - 180 / n):
            star = hankin(v, angle)
            corners = [(star.midpoints[i], star.inner[i]) for i in range(n)]
            corners += [(star.midpoints[(i + 1) % n], star.inner[i]) for i in range(n)]
            assert unordered(hankin_segments(v, angle)) == unordered(corners), (n, angle)


def test_irregular_tiles_keep_every_meeting_inside():
    """Kaplan's pairing for irregular tiles (pl-ase): in a long thin rectangle the corner
    pairing sends star points outside the tile; the general pairing keeps every strap
    inside, each ray joined once."""
    import numpy as np
    from shapely.geometry import Point, Polygon

    from persian_light.persia.hankin import hankin, hankin_segments

    tiles = {
        "long rectangle": [(0, 0), (4, 0), (4, 0.6), (0, 0.6)],
        "irregular pentagon": [(0, 0), (3, 0), (3.6, 1.2), (1.2, 2.4), (-0.4, 1.0)],
        "kite": [(0, 0), (1, -0.6), (3.5, 0), (1, 0.6)],
    }
    rect = np.array(tiles["long rectangle"], float)
    star = hankin(rect, 60)
    assert not all(Polygon(rect).buffer(1e-9).covers(Point(p)) for p in star.inner)  # the old way
    for name, v in tiles.items():
        poly = Polygon(v).buffer(1e-7)
        for angle in (35, 55, 72):
            segs = hankin_segments(v, angle)
            assert segs, name
            for a, b in segs:
                assert poly.covers(Point(a)) and poly.covers(Point(b)), (name, angle)
            starts = [tuple(np.round(a, 9)) for a, _ in segs]
            # Each edge midpoint sends two rays, each drawn at most once.
            assert max(starts.count(s) for s in set(starts)) <= 2, (name, angle)
