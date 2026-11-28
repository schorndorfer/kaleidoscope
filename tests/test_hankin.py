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
