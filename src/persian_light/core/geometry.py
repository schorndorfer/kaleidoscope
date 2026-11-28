"""Small 2D geometry helpers on numpy arrays.

Points are length-2 float arrays; polygons are (n, 2) arrays of vertices in order.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike, NDArray

Array = NDArray[np.float64]


def as_point(p: ArrayLike) -> Array:
    return np.asarray(p, dtype=np.float64).reshape(2)


def regular_polygon(
    center: ArrayLike, sides: int, circumradius: float, start_angle: float = 0.0
) -> Array:
    """Vertices of a regular polygon, counter-clockwise from ``start_angle`` (radians)."""
    if sides < 3:
        raise ValueError("a polygon needs at least 3 sides")
    c = as_point(center)
    angles = start_angle + 2 * np.pi * np.arange(sides) / sides
    return np.column_stack(
        [c[0] + circumradius * np.cos(angles), c[1] + circumradius * np.sin(angles)]
    )


def cross2(a: ArrayLike, b: ArrayLike) -> float:
    """z-component of the cross product of two 2D vectors."""
    return float(a[0] * b[1] - a[1] * b[0])  # type: ignore[index]


def unit(v: ArrayLike) -> Array:
    v = np.asarray(v, dtype=np.float64)
    n = float(np.hypot(v[0], v[1]))
    if n == 0:
        raise ValueError("zero-length vector")
    return v / n


def intersect_lines(
    p: ArrayLike, u: ArrayLike, q: ArrayLike, v: ArrayLike, eps: float = 1e-9
) -> Array | None:
    """Intersection of lines p + t·u and q + s·v, or None if (nearly) parallel.

    ``eps`` is compared against |u × v|, so pass unit direction vectors.
    """
    d = cross2(u, v)
    if abs(d) < eps:
        return None
    t = cross2(np.subtract(q, p), v) / d
    return as_point(p) + t * np.asarray(u, dtype=np.float64)


def signed_area(vertices: Sequence[ArrayLike] | Array) -> float:
    pts = np.asarray(vertices, dtype=np.float64)
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def centroid(vertices: Sequence[ArrayLike] | Array) -> Array:
    """Area centroid of a simple polygon."""
    pts = np.asarray(vertices, dtype=np.float64)
    x, y = pts[:, 0], pts[:, 1]
    xn, yn = np.roll(x, -1), np.roll(y, -1)
    c = x * yn - xn * y
    a = 0.5 * c.sum()
    if abs(a) < 1e-15:
        return pts.mean(axis=0)
    return np.array([((x + xn) * c).sum(), ((y + yn) * c).sum()]) / (6 * a)
