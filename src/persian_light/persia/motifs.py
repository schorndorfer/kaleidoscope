"""Curvilinear motifs of Persian carpets and tilework: the vocabulary the carpets are composed
from (pl-73x).

The core's patterns so far are straight-line geometry (Hankin stars, girih). Carpets of
Kashan, Isfahan and Tabriz are drawn in curves: scrolling *islimi* vines with leaves and
buds, *shah abbasi* palmettes (a fan of lobed petals round a heart), rosettes, and the
split-leaf arabesque (a leaf forked into two curling lobes). These are general motifs of
the tradition, logged in docs/references.md for the expert review; the compositions made
from them are ours.

Every motif is geometry in metres (y up), returned as shapes tagged with a role ("stem",
"leaf", "petal", "heart", ...) so a carpet can colour them by role, as the tile palettes
do. Deterministic: the same arguments give the same shapes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

XY = tuple[float, float]


@dataclass(frozen=True)
class Shape:
    """A filled region of a motif and the part it plays."""

    polygon: Polygon
    role: str


# --------------------------------------------------------------------------- curves


def bezier(p0: XY, p1: XY, p2: XY, p3: XY, n: int = 32) -> np.ndarray:
    """A cubic Bézier curve from p0 to p3, pulled toward p1 and p2, as n points."""
    t = np.linspace(0.0, 1.0, n)[:, None]
    a, b, c, d = (np.asarray(p, dtype=float) for p in (p0, p1, p2, p3))
    return (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t**2 * c + t**3 * d


def spiral(centre: XY, r0: float, r1: float, start: float, turns: float, n: int = 64) -> np.ndarray:
    """A logarithmic spiral round ``centre`` from radius r0 to r1, starting at angle
    ``start`` (radians) and winding ``turns`` times (negative: clockwise): a vine's scroll."""
    t = np.linspace(0.0, 1.0, n)
    r = r0 * (r1 / r0) ** t
    a = start + 2 * np.pi * turns * t
    return np.column_stack([centre[0] + r * np.cos(a), centre[1] + r * np.sin(a)])


def thicken(path: np.ndarray, w0: float, w1: float) -> Polygon:
    """A stem along ``path``: its width tapering from w0 at the start to w1 at the end."""
    p = np.asarray(path, dtype=float)
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
    normal = np.column_stack([-d[:, 1], d[:, 0]])
    w = np.linspace(w0, w1, len(p))[:, None] / 2
    left, right = p + normal * w, p - normal * w
    return _valid(Polygon(np.vstack([left, right[::-1]])))


# --------------------------------------------------------------------------- motifs


def leaf(base: XY, tip: XY, width: float, bend: float = 0.0) -> Shape:
    """A pointed leaf from ``base`` to ``tip``, ``width`` across at its widest; ``bend``
    (a fraction of its length) curves it to one side."""
    b, t = np.asarray(base, float), np.asarray(tip, float)
    axis = t - b
    length = float(np.linalg.norm(axis))
    u = axis / length
    n = np.array([-u[1], u[0]])
    lean = n * bend * length
    side_a = bezier(
        b, b + axis * 0.3 + n * width * 0.9 + lean, b + axis * 0.75 + n * width * 0.5 + lean, t
    )
    side_b = bezier(
        t, b + axis * 0.75 - n * width * 0.5 + lean, b + axis * 0.3 - n * width * 0.9 + lean, b
    )
    return Shape(_valid(Polygon(np.vstack([side_a, side_b[1:]]))), "leaf")


def rosette(
    centre: XY, radius: float, petals: int = 8, heart: float = 0.3, turn: float = 0.0
) -> list[Shape]:
    """A flower seen from above: ``petals`` lens-shaped petals round a round heart."""
    cx, cy = centre
    out = []
    for k in range(petals):
        a = turn + 2 * np.pi * k / petals
        tip = (cx + radius * math.cos(a), cy + radius * math.sin(a))
        base = (cx + radius * heart * 0.6 * math.cos(a), cy + radius * heart * 0.6 * math.sin(a))
        petal = leaf(base, tip, radius * math.sin(math.pi / petals) * 0.95)
        out.append(Shape(petal.polygon, "petal"))
    disc = _circle(centre, radius * heart)
    return [*out, Shape(disc, "heart")]


def palmette(base: XY, height: float, lobes: int = 7, turn: float = 0.0) -> list[Shape]:
    """A shah abbasi palmette: a fan-shaped bloom rising from ``base`` (pointing up, or
    turned by ``turn`` radians), built as three nested fans with scalloped rims (``lobes``
    scallops round the outer one, fewer within), a pointed crown rising from its heart and
    two small calyx leaves at its foot. Mirror-symmetric about its axis."""
    h = height
    shapes: list[Shape] = []
    for radius, count, role in (
        (h * 0.78, lobes, "petal"),
        (h * 0.56, max(3, lobes - 2), "body"),
        (h * 0.34, max(3, lobes - 4), "inner"),
    ):
        shapes.append(Shape(_fan((0.0, h * 0.12), radius, count, spread=math.radians(105)), role))
    shapes.append(Shape(leaf((0.0, h * 0.3), (0.0, h * 1.0), h * 0.16).polygon, "crown"))
    shapes.append(Shape(_circle((0.0, h * 0.14), h * 0.1), "heart"))
    for side in (-1, 1):
        calyx = leaf((0.0, h * 0.08), (side * h * 0.42, -h * 0.02), h * 0.11, bend=-0.25 * side)
        shapes.append(Shape(calyx.polygon, "leaf"))
    return [_place(sh, base, turn) for sh in shapes]


def split_leaf(base: XY, length: float, turn: float = 0.0, curl: float = 1.0) -> list[Shape]:
    """The islimi split-leaf (the arabesque): a leaf forked from its stem into two full lobes
    sweeping apart, their tips hooking back down. Mirror-symmetric, pointing up (or turned)."""
    L = length
    shapes = []
    for side in (-1, 1):
        k = side * curl
        lobe = np.vstack(
            [
                bezier(
                    (0.0, 0.0),
                    (side * 0.08 * L, 0.55 * L),
                    (k * 0.78 * L, 1.02 * L),
                    (k * 0.74 * L, 0.52 * L),
                ),
                bezier(
                    (k * 0.74 * L, 0.52 * L),
                    (k * 0.6 * L, 0.74 * L),
                    (side * 0.22 * L, 0.42 * L),
                    (0.0, 0.0),
                )[1:],
            ]
        )
        shapes.append(Shape(_valid(Polygon(lobe)), "arabesque"))
    return [_place(sh, base, turn) for sh in shapes]


def vine(
    path: np.ndarray,
    width: float,
    leaf_every: float,
    leaf_size: float,
    buds: bool = True,
    first_side: int = 1,
) -> list[Shape]:
    """A scrolling vine: a stem along ``path`` tapering to its end, with leaves budding off
    it every ``leaf_every`` metres, alternating sides (the first on the left of the path's
    direction, or the right for ``first_side`` -1), and a small bud at its tip."""
    p = np.asarray(path, dtype=float)
    shapes = [Shape(thicken(p, width, width * 0.35), "stem")]
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    along = np.concatenate([[0.0], np.cumsum(seg)])
    total = along[-1]
    side = first_side
    s = leaf_every * 0.5
    while s < total - leaf_every * 0.3:
        i = int(np.searchsorted(along, s))
        i = min(max(i, 1), len(p) - 1)
        d = p[i] - p[i - 1]
        d /= max(np.linalg.norm(d), 1e-12)
        n = np.array([-d[1], d[0]]) * side
        direction = 0.55 * d + n  # leaves lean forward along the vine
        direction /= np.linalg.norm(direction)
        base = p[i]
        tip = base + direction * leaf_size
        shapes.append(leaf(tuple(base), tuple(tip), leaf_size * 0.38, bend=0.15 * side))
        side = -side
        s += leaf_every
    if buds:
        shapes.append(Shape(_circle(tuple(p[-1]), width * 1.1), "bud"))
    return shapes


# --------------------------------------------------------------------------- helpers


def mirror(shapes: list[Shape], axis_x: float = 0.0) -> list[Shape]:
    """The shapes reflected across the vertical line x = ``axis_x``."""
    out = []
    for s in shapes:
        pts = np.asarray(s.polygon.exterior.coords)
        pts = np.column_stack([2 * axis_x - pts[:, 0], pts[:, 1]])
        out.append(Shape(_valid(Polygon(pts[::-1])), s.role))
    return out


def outline(shapes: list[Shape]) -> Polygon:
    """Everything a motif covers, as one region (for clearing a ground under it)."""
    return unary_union([s.polygon for s in shapes])


def _fan(apex: XY, radius: float, scallops: int, spread: float, n: int = 160) -> Polygon:
    """A fan from ``apex``, ``spread`` radians either side of straight up, its rim scalloped
    into ``scallops`` rounded lobes."""
    t = np.linspace(-1.0, 1.0, n)
    theta = math.pi / 2 + t * spread
    bump = np.abs(np.sin((t + 1) / 2 * scallops * math.pi))
    r = radius * (0.84 + 0.16 * bump)
    rim = np.column_stack([apex[0] + r * np.cos(theta), apex[1] + r * np.sin(theta)])
    return _valid(Polygon(np.vstack([[apex], rim])))


def _place(shape: Shape, origin: XY, turn: float) -> Shape:
    pts = np.asarray(shape.polygon.exterior.coords)
    c, s = math.cos(turn), math.sin(turn)
    rotated = np.column_stack([pts[:, 0] * c - pts[:, 1] * s, pts[:, 0] * s + pts[:, 1] * c])
    return Shape(_valid(Polygon(rotated + np.asarray(origin, dtype=float))), shape.role)


def _circle(centre: XY, radius: float, n: int = 32) -> Polygon:
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return Polygon(
        np.column_stack([centre[0] + radius * np.cos(a), centre[1] + radius * np.sin(a)])
    )


def _valid(poly: Polygon) -> Polygon:
    """A clean polygon (a self-touching outline, as a curled lobe can make, repaired)."""
    if poly.is_valid:
        return poly
    fixed = poly.buffer(0)
    if fixed.geom_type == "MultiPolygon":
        fixed = max(fixed.geoms, key=lambda g: g.area)
    return fixed
