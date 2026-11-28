"""Archimedean tilings as lattices of regular polygons.

Each tiling is a lattice (vectors ``a``, ``b``) plus the polygons placed in one lattice
cell. All tilings are edge-to-edge with the given edge length.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import ArrayLike

from persian_light.core.geometry import Array, as_point, regular_polygon

TILINGS: tuple[str, ...] = ("4.4.4.4", "6.6.6", "4.8.8", "3.12.12", "4.6.12", "3.4.6.4")


@dataclass(frozen=True)
class Shape:
    """A regular polygon placed at ``offset`` within a lattice cell."""

    sides: int
    circumradius: float
    start_angle: float
    offset: tuple[float, float] = (0.0, 0.0)


@dataclass(frozen=True)
class TilingSpec:
    name: str
    edge: float
    a: tuple[float, float]
    b: tuple[float, float]
    shapes: tuple[Shape, ...]

    @property
    def max_sides(self) -> int:
        return max(s.sides for s in self.shapes)


@dataclass(frozen=True, eq=False)
class Tile:
    sides: int
    center: Array
    vertices: Array = field(repr=False)


def circumradius(sides: int, edge: float) -> float:
    return edge / (2 * math.sin(math.pi / sides))


def inradius(sides: int, edge: float) -> float:
    return edge / (2 * math.tan(math.pi / sides))


def _cell_squares(a: Array, b: Array, edge: float) -> list[Shape]:
    """Squares sitting between neighbouring lattice points along a, b and b - a."""
    out = []
    for d in (a, b, b - a):
        theta = math.atan2(d[1], d[0])
        out.append(Shape(4, circumradius(4, edge), theta + math.pi / 4, (d[0] / 2, d[1] / 2)))
    return out


def archimedean(name: str, edge: float = 1.0) -> TilingSpec:
    """Lattice description of a named Archimedean tiling (vertex-configuration notation)."""
    s = edge
    pi = math.pi
    sqrt3 = math.sqrt(3)

    if name == "4.4.4.4":
        return TilingSpec(name, s, (s, 0), (0, s), (Shape(4, circumradius(4, s), pi / 4),))

    if name == "6.6.6":
        q = sqrt3 * s
        return TilingSpec(name, s, (q, 0), (q / 2, 1.5 * s), (Shape(6, s, pi / 6),))

    if name == "4.8.8":
        r = inradius(8, s)
        return TilingSpec(
            name,
            s,
            (2 * r, 0),
            (0, 2 * r),
            (Shape(8, circumradius(8, s), pi / 8), Shape(4, circumradius(4, s), 0, (r, r))),
        )

    if name == "3.12.12":
        r = inradius(12, s)
        a, b = np.array([2 * r, 0.0]), np.array([r, sqrt3 * r])
        c = (a + b) / 3
        return TilingSpec(
            name,
            s,
            tuple(a),
            tuple(b),
            (
                Shape(12, circumradius(12, s), pi / 12),
                Shape(3, circumradius(3, s), pi / 6, tuple(c)),
                Shape(3, circumradius(3, s), pi / 2, tuple(2 * c)),
            ),
        )

    if name == "4.6.12":
        d = 2 * inradius(12, s) + s
        a, b = np.array([d, 0.0]), np.array([d / 2, d * sqrt3 / 2])
        c = (a + b) / 3
        return TilingSpec(
            name,
            s,
            tuple(a),
            tuple(b),
            (
                Shape(12, circumradius(12, s), pi / 12),
                *_cell_squares(a, b, s),
                Shape(6, s, 0.0, tuple(c)),
                Shape(6, s, 0.0, tuple(2 * c)),
            ),
        )

    if name == "3.4.6.4":
        d = 2 * inradius(6, s) + s
        a, b = np.array([d, 0.0]), np.array([d / 2, d * sqrt3 / 2])
        c = (a + b) / 3
        return TilingSpec(
            name,
            s,
            tuple(a),
            tuple(b),
            (
                Shape(6, s, pi / 6),
                *_cell_squares(a, b, s),
                Shape(3, circumradius(3, s), pi / 2, tuple(c)),
                Shape(3, circumradius(3, s), pi / 6, tuple(2 * c)),
            ),
        )

    raise ValueError(f"unknown tiling {name!r}; choose from {', '.join(TILINGS)}")


def tile_region(
    spec: TilingSpec,
    bounds: tuple[float, float, float, float],
    origin: ArrayLike = (0.0, 0.0),
) -> list[Tile]:
    """All whole tiles that overlap the rectangle ``bounds`` = (xmin, ymin, xmax, ymax).

    Tiles are not clipped; clip at export time.
    """
    xmin, ymin, xmax, ymax = bounds
    o = as_point(origin)
    a, b = np.asarray(spec.a, float), np.asarray(spec.b, float)
    inv = np.linalg.inv(np.column_stack([a, b]))
    margin = max(s.circumradius + float(np.hypot(*s.offset)) for s in spec.shapes)

    corners = np.array(
        [
            [xmin - margin, ymin - margin],
            [xmax + margin, ymin - margin],
            [xmin - margin, ymax + margin],
            [xmax + margin, ymax + margin],
        ]
    )
    ij = (inv @ (corners - o).T).T
    i0, j0 = np.floor(ij.min(axis=0)).astype(int) - 1
    i1, j1 = np.ceil(ij.max(axis=0)).astype(int) + 1

    tiles: list[Tile] = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            base = o + i * a + j * b
            for shape in spec.shapes:
                c = base + np.asarray(shape.offset, float)
                verts = regular_polygon(c, shape.sides, shape.circumradius, shape.start_angle)
                lo, hi = verts.min(axis=0), verts.max(axis=0)
                if hi[0] <= xmin or lo[0] >= xmax or hi[1] <= ymin or lo[1] >= ymax:
                    continue
                tiles.append(Tile(shape.sides, c, verts))
    return tiles
