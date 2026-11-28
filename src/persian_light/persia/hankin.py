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

from persian_light.core.geometry import Array, centroid, intersect_lines, regular_polygon, unit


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
    ray intersections outside it; those will need Kaplan's ray-length rules.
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
