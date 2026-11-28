"""Girih: the five tiles of Persian strapwork and the patterns grown from them.

All five tiles have unit edges and every angle is a multiple of 36°. Each is decorated by
lines (straps) leaving every edge midpoint at 54° to the edge. Because neighbouring tiles
use the same rule at a shared midpoint, a strap continues in a straight line across the
edge, so the tile edges disappear and only the continuous strapwork is seen.

Reference: P. J. Lu and P. J. Steinhardt, "Decagonal and quasi-crystalline tilings in
medieval Islamic architecture", Science 315 (2007).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import ArrayLike
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union
from shapely.prepared import prep

from persian_light.core.geometry import Array, centroid, cross2, unit

TILE_ANGLES: dict[str, tuple[int, ...]] = {
    "decagon": (144,) * 10,
    "pentagon": (108,) * 5,
    "hexagon": (72, 144, 144, 72, 144, 144),  # elongated hexagon
    "bowtie": (72, 72, 216, 72, 72, 216),
    "rhombus": (72, 108, 72, 108),
}
STRAP_ANGLE = 54.0
_EPS = 1e-7


@dataclass(frozen=True, eq=False)
class GirihTile:
    kind: str
    vertices: Array = field(repr=False)  # counter-clockwise

    @property
    def polygon(self) -> Polygon:
        return Polygon(self.vertices)


def tile_template(kind: str, edge: float = 1.0) -> Array:
    """Vertices of a girih tile, counter-clockwise, first edge along +x from the origin."""
    angles = TILE_ANGLES[kind]
    pts = [np.zeros(2)]
    heading = 0.0
    for k in range(len(angles) - 1):
        pts.append(pts[-1] + edge * np.array([math.cos(heading), math.sin(heading)]))
        heading += math.radians(180 - angles[k + 1])
    out = np.array(pts)
    assert np.allclose(out[-1] + edge * np.array([math.cos(heading), math.sin(heading)]), 0)
    return out


def glue(kind: str, edge_index: int, p: ArrayLike, q: ArrayLike) -> GirihTile:
    """Place a tile so its edge ``edge_index`` lies on segment q → p.

    Pass an existing tile's edge as (p, q) in that tile's counter-clockwise order; the new
    tile then sits on the other side of it, also counter-clockwise.
    """
    p, q = np.asarray(p, float), np.asarray(q, float)
    t = tile_template(kind, float(np.linalg.norm(q - p)))
    n = len(t)
    a, b = t[edge_index], t[(edge_index + 1) % n]
    ang = math.atan2(*(p - q)[::-1]) - math.atan2(*(b - a)[::-1])
    rot = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
    verts = (t - a) @ rot.T + q
    return GirihTile(kind, verts)


# --------------------------------------------------------------------------- strapwork


def straps(vertices: ArrayLike, angle: float = STRAP_ANGLE) -> list[tuple[Array, Array]]:
    """Strap segments inside one tile, as (start, end) pairs.

    Rays leave every edge midpoint at ``angle`` to the edge. Around each corner, the two
    rays aimed at it meet on its bisector (Hankin's construction). At a reflex corner (the
    bowtie's 216° waist) that meeting point falls outside the tile, so those rays instead
    pair across the waist with the partner they meet first.
    """
    v = np.asarray(vertices, dtype=float)
    n = len(v)
    poly = Polygon(v).buffer(1e-9)
    th = math.radians(angle)
    co, si = math.cos(th), math.sin(th)

    mids = (v + np.roll(v, -1, axis=0)) / 2
    edges = np.array([unit(e) for e in np.roll(v, -1, axis=0) - v])
    sign = 1.0 if Polygon(v).exterior.is_ccw else -1.0
    normals = sign * np.column_stack([-edges[:, 1], edges[:, 0]])  # inward

    # Ray toward corner k+1 from edge k, and toward corner k from edge k.
    fwd = [(mids[k], co * edges[k] + si * normals[k]) for k in range(n)]
    back = [(mids[k], -co * edges[k] + si * normals[k]) for k in range(n)]

    segs: list[tuple[Array, Array]] = []
    loose: list[tuple[Array, Array]] = []
    for k in range(n):
        k1 = (k + 1) % n
        (p, u), (q, w) = fwd[k], back[k1]
        x = _meet(p, u, q, w)
        if x is None:  # collinear: the rays meet halfway between the midpoints
            x = (p + q) / 2
        if x is not None and poly.covers(Point(x)):
            segs += [(p, x), (q, x)]
        else:
            loose += [fwd[k], back[k1]]

    # Pair the leftover rays by mutual nearest meeting inside the tile.
    best: dict[int, tuple[float, int, Array]] = {}
    for i, (p, u) in enumerate(loose):
        for j, (q, w) in enumerate(loose):
            if i == j:
                continue
            d = cross2(u, w)
            if abs(d) < 1e-12:
                continue
            ti = cross2(q - p, w) / d
            tj = cross2(q - p, u) / d
            if ti > _EPS and tj > _EPS:
                x = p + ti * u
                if poly.covers(Point(x)) and (i not in best or ti < best[i][0]):
                    best[i] = (ti, j, x)
    for i, (_, j, x) in best.items():
        if i < j and best.get(j, (0, -1))[1] == i:
            segs += [(loose[i][0], x), (loose[j][0], x)]
    return segs


def _meet(p: Array, u: Array, q: Array, w: Array) -> Array | None:
    """Forward intersection of rays p + t·u and q + s·w (t, s > 0)."""
    d = cross2(u, w)
    if abs(d) < 1e-12:
        return None
    t = cross2(q - p, w) / d
    s_ = cross2(q - p, u) / d
    if t <= _EPS or s_ <= _EPS:
        return np.array([np.inf, np.inf])
    return p + t * u


# --------------------------------------------------------------------------- growth


def _key(p: Array) -> tuple[float, float]:
    return (round(float(p[0]), 6) + 0.0, round(float(p[1]), 6) + 0.0)


class GrowthFailed(RuntimeError):
    pass


class _Patch:
    """Edge-to-edge patch with undo, for backtracking search."""

    def __init__(self) -> None:
        self.tiles: list[GirihTile] = []
        self.polys: list[Polygon] = []
        self.angle_at: dict[tuple[float, float], int] = {}
        self.open_edges: dict[tuple, tuple[Array, Array]] = {}
        self._log: list[tuple[list, list]] = []

    def add(self, tile: GirihTile) -> None:
        self.tiles.append(tile)
        self.polys.append(tile.polygon)
        v = tile.vertices
        n = len(v)
        for k, ang in enumerate(TILE_ANGLES[tile.kind]):
            kk = _key(v[k])
            self.angle_at[kk] = self.angle_at.get(kk, 0) + ang
        removed, added = [], []
        for k in range(n):
            a, b = v[k], v[(k + 1) % n]
            rev = (_key(b), _key(a))
            if rev in self.open_edges:
                removed.append((rev, self.open_edges.pop(rev)))
            else:
                key = (_key(a), _key(b))
                self.open_edges[key] = (a, b)
                added.append(key)
        self._log.append((removed, added))

    def undo(self) -> None:
        tile = self.tiles.pop()
        self.polys.pop()
        for k, ang in enumerate(TILE_ANGLES[tile.kind]):
            kk = _key(tile.vertices[k])
            self.angle_at[kk] -= ang
            if self.angle_at[kk] == 0:
                del self.angle_at[kk]
        removed, added = self._log.pop()
        for key in added:
            del self.open_edges[key]
        for key, val in removed:
            self.open_edges[key] = val

    def rest(self, p: Array) -> int:
        return 360 - self.angle_at.get(_key(p), 0)

    def fits(self, tile: GirihTile) -> bool:
        for k, ang in enumerate(TILE_ANGLES[tile.kind]):
            rest = self.rest(tile.vertices[k]) - ang
            if rest < 0 or 0 < rest < 72:
                return False
        poly = tile.polygon
        lo, hi = tile.vertices.min(axis=0), tile.vertices.max(axis=0)
        for other in self.polys:
            b = other.bounds
            if b[2] < lo[0] or b[0] > hi[0] or b[3] < lo[1] or b[1] > hi[1]:
                continue
            if other.intersection(poly).area > 1e-6:
                return False
        # Edge-to-edge: a new corner may not land in the middle of an open edge.
        fresh = np.array([p for p in tile.vertices if _key(p) not in self.angle_at])
        if len(fresh) and self.open_edges:
            ab = np.array(list(self.open_edges.values()))  # (E, 2, 2)
            a, d = ab[:, 0], ab[:, 1] - ab[:, 0]
            rel = fresh[:, None, :] - a[None]  # (V, E, 2)
            t = np.clip(np.einsum("vei,ei->ve", rel, d) / np.einsum("ei,ei->e", d, d), 0, 1)
            gap = np.linalg.norm(rel - t[..., None] * d[None], axis=2)
            if np.any(gap < 1e-6):
                return False
        return True


DEFAULT_ORDER = ("decagon", "bowtie", "hexagon", "pentagon", "rhombus")


def grow_patch(
    region: Polygon,
    *,
    seed: str = "decagon",
    order: Sequence[str] = DEFAULT_ORDER,
    center: ArrayLike | None = None,
    budget: int = 20000,
) -> list[GirihTile]:
    """Grow an edge-to-edge girih patch from a seed tile until it covers ``region``.

    Depth-first search with backtracking. At each step it fills the open edge at the
    tightest corner (least angle left), since a corner with little room has few options
    and leaving it until later is how holes appear. Tile kinds are tried in ``order``, so
    the order shapes the look of the pattern. Raises GrowthFailed if ``budget`` placements
    are not enough.
    """
    c = np.asarray(center if center is not None else region.centroid.coords[0], float)
    t0 = tile_template(seed)
    patch = _Patch()
    patch.add(GirihTile(seed, t0 - centroid(t0) + c))
    target = prep(region.buffer(2.0))  # beyond the largest tile, so the region is covered
    steps = 0

    def next_edge() -> tuple[Array, Array] | None:
        best, best_score = None, None
        for a, b in patch.open_edges.values():
            m = (a + b) / 2
            if not target.contains(Point(m)):
                continue
            score = (min(patch.rest(a), patch.rest(b)), float(np.linalg.norm(m - c)))
            if best_score is None or score < best_score:
                best, best_score = (a, b), score
        return best

    def solve() -> bool:
        nonlocal steps
        edge = next_edge()
        if edge is None:
            return True
        a, b = edge
        for kind in order:
            for j in range(len(TILE_ANGLES[kind])):
                tile = glue(kind, j, a, b)
                if not patch.fits(tile):
                    continue
                steps += 1
                if steps > budget:
                    raise GrowthFailed(f"no complete patch within {budget} placements")
                patch.add(tile)
                if solve():
                    return True
                patch.undo()
        return False

    import sys

    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(limit, 10000))
    try:
        if not solve():
            raise GrowthFailed("search exhausted without covering the region")
    finally:
        sys.setrecursionlimit(limit)
    return patch.tiles


# --------------------------------------------------------------------------- regions


@dataclass(frozen=True, eq=False)
class GirihRegion:
    polygon: Polygon
    tile_kind: str
    ground: bool  # True for pieces against the tile edge, which merge across tiles


def tile_regions(tile: GirihTile, angle: float = STRAP_ANGLE) -> list[GirihRegion]:
    """Split a tile into the regions its straps enclose.

    Regions that run along the tile's edge are *ground*: the matching pieces of the
    neighbouring tile continue them, so they share one colour and the tile edges vanish.
    The enclosed regions (stars, the bowtie's waist) are coloured by tile kind.
    """
    poly = tile.polygon
    lines = [LineString([a, b]) for a, b in straps(tile.vertices, angle)]
    pieces = polygonize(unary_union([poly.exterior, *lines]))
    out = []
    for piece in pieces:
        if piece.area < 1e-9 or not poly.buffer(1e-7).contains(piece):
            continue
        along_edge = piece.boundary.intersection(poly.exterior.buffer(1e-7)).length > 1e-4
        out.append(GirihRegion(piece, tile.kind, along_edge))
    return out


def patch_straps(tiles: Iterable[GirihTile], angle: float = STRAP_ANGLE):
    for t in tiles:
        yield from straps(t.vertices, angle)
