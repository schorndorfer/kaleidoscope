"""Hankin's polygons-in-contact method for Islamic star patterns.

From the midpoint of every edge of a base tiling, two rays leave at the *contact angle*
(measured from the edge, inward). Where the rays of neighbouring edges meet, they form
the points of a star inside each tile. Sweeping the contact angle sweeps through a whole
family of patterns from one base tiling.

Reference: C. S. Kaplan, "Islamic star patterns from polygons in contact" (2005).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike
from shapely.geometry import LineString, Point, Polygon

from persian_light.core.geometry import (
    Array,
    centroid,
    cross2,
    intersect_lines,
    regular_polygon,
    unit,
)

_EPS = 1e-7


@dataclass(frozen=True, eq=False)
class Star:
    """Star inside one tile: edge midpoints alternating with ray intersections."""

    midpoints: Array  # (n, 2): midpoint of edge i (vertex i → i+1)
    inner: Array  # (n, 2): where rays from edges i and i+1 meet

    @property
    def outline(self) -> Array:
        """Closed star polygon: m0, p0, m1, p1, …  (2n vertices)."""
        n = len(self.midpoints)
        out = np.empty((2 * n, 2))
        out[0::2] = self.midpoints
        out[1::2] = self.inner
        return out


def hankin(vertices: ArrayLike, contact_angle: float) -> Star:
    """Star for one convex polygon at ``contact_angle`` degrees, 0 < angle < 90.

    At the special angle where a tile's adjacent rays are collinear (for a regular n-gon,
    90° − 180°/n: 45° for squares, 60° for hexagons, 67.5° for octagons), the meeting
    point is taken as its continuous limit, the midpoint between the two edge midpoints.

    For regular polygons every star point lies inside the tile. Irregular tiles can send
    ray intersections outside it; ``hankin_segments`` pairs their rays so none does.
    """
    if not 0 < contact_angle < 90:
        raise ValueError("contact angle must be strictly between 0 and 90 degrees")
    pts = np.asarray(vertices, dtype=np.float64)
    n = len(pts)
    c = centroid(pts)
    th = math.radians(contact_angle)
    co, si = math.cos(th), math.sin(th)

    mids = (pts + np.roll(pts, -1, axis=0)) / 2
    edges = np.array([unit(e) for e in np.roll(pts, -1, axis=0) - pts])
    normals = np.column_stack([-edges[:, 1], edges[:, 0]])
    flip = np.einsum("ij,ij->i", normals, c - mids) < 0
    normals[flip] *= -1

    inner = np.empty((n, 2))
    for i in range(n):
        k = (i + 1) % n
        u = co * edges[i] + si * normals[i]  # from midpoint i toward vertex k
        v = -co * edges[k] + si * normals[k]  # from midpoint k back toward vertex k
        p = intersect_lines(mids[i], u, mids[k], v)
        inner[i] = (mids[i] + mids[k]) / 2 if p is None else p
    return Star(mids, inner)


def rosette(center: ArrayLike, sides: int, star: Star, scale: float = 0.5) -> Array:
    """Small regular polygon at the tile centre, aligned with the star's inner points."""
    c = np.asarray(center, dtype=np.float64)
    d = star.inner[0] - c
    return regular_polygon(c, sides, scale * float(np.hypot(*d)), math.atan2(d[1], d[0]))


def hankin_segments(vertices: ArrayLike, contact_angle: float) -> list[tuple[Array, Array]]:
    """Hankin's construction for any simple polygon, convex or not, regular or not: the
    strap segments inside it, as (start, end) pairs, each from an edge midpoint to where
    its ray meets its partner's.

    Every edge sends two rays inward at ``contact_angle``, one toward each of its corners.
    Which rays join is decided as Kaplan describes for irregular tiles (as the author
    understands it; to check against the 2005 paper): every pair of rays from different
    edges that meet inside the polygon is a candidate, and candidates are taken in order of
    the rays' combined length, shortest first, each ray joining only once. In a regular
    polygon the shortest meetings are the corners' (each corner's two rays on its bisector),
    so this gives ``hankin``'s star exactly; in an irregular one a ray whose corner partner
    would meet outside the tile (a reflex corner, a long thin tile) joins the nearest ray it
    does meet inside. Two rays on one line heading toward each other meet halfway. A ray
    left without a partner runs on to the polygon's edge.
    """
    if not 0 < contact_angle < 90:
        raise ValueError("contact angle must be strictly between 0 and 90 degrees")
    v = np.asarray(vertices, dtype=np.float64)
    n = len(v)
    shape = Polygon(v)
    inside = shape.buffer(1e-9)
    th = math.radians(contact_angle)
    co, si = math.cos(th), math.sin(th)
    mids = (v + np.roll(v, -1, axis=0)) / 2
    edges = np.array([unit(e) for e in np.roll(v, -1, axis=0) - v])
    sign = 1.0 if shape.exterior.is_ccw else -1.0
    normals = sign * np.column_stack([-edges[:, 1], edges[:, 0]])  # inward
    # Two rays per edge: toward corner k+1, and toward corner k.
    rays = [(k, mids[k], co * edges[k] + si * normals[k]) for k in range(n)]
    rays += [(k, mids[k], -co * edges[k] + si * normals[k]) for k in range(n)]

    candidates: list[tuple[float, int, int, Array]] = []
    for i, (ei, p, u) in enumerate(rays):
        for j in range(i + 1, len(rays)):
            ej, q, w = rays[j]
            if ei == ej:
                continue
            d = cross2(u, w)
            gap = q - p
            if abs(d) < 1e-12:
                # Parallel: they meet only if on one line, heading toward each other.
                if abs(cross2(gap, u)) < 1e-9 and np.dot(u, w) < 0 and np.dot(gap, u) > 0:
                    x = (p + q) / 2
                    candidates.append((float(np.linalg.norm(gap)), i, j, x))
                continue
            t = cross2(gap, w) / d
            s_ = cross2(gap, u) / d
            if t <= _EPS or s_ <= _EPS:
                continue
            x = p + t * u
            if inside.covers(Point(x)):
                candidates.append((t + s_, i, j, x))
    candidates.sort(key=lambda c: c[0])

    used: set[int] = set()
    segs: list[tuple[Array, Array]] = []
    for _, i, j, x in candidates:
        if i in used or j in used:
            continue
        used.update((i, j))
        segs += [(rays[i][1], x), (rays[j][1], x)]
    # A ray without a partner runs on until it leaves the polygon.
    reach = 4 * float(np.ptp(v, axis=0).max())
    for i, (_, p, u) in enumerate(rays):
        if i in used:
            continue
        hit = LineString([p + u * 1e-6, p + u * reach]).intersection(shape.exterior)
        pts = [np.array(g.coords[0]) for g in getattr(hit, "geoms", [hit]) if not g.is_empty]
        if pts:
            segs.append((p, min(pts, key=lambda q: float(np.linalg.norm(q - p)))))
    return segs
