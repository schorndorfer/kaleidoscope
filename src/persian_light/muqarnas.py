"""Muqarnas: a stepped, corbelled vault built from tiers of small concave cells.

This is the milestone 1.2 spike: a half-dome hood over a polygonal niche, generated from
a 2D cell plan, the way medieval builders recorded muqarnas on plaster plans (e.g. the
Takht-i Sulayman plate).

Plan coordinates are metres with z up. The niche opens toward +y: its front edge lies on
y = 0 and its back wall curves around behind it (y ≤ 0). Concentric half-rings shrink
toward the front centre as the tiers rise, so the hood is lowest at the back wall and
highest at its crown above the opening, like a semi-dome.

Between ring i (outer, lower) and ring i+1 (inner, higher) the plan band is zipped into
triangular cells. Alternate rings are rotated by half a step, so each tier's cells sit
over the joints of the tier below. Two kinds of cell:

- *hanging*: an edge on the outer ring, apex on the inner ring
- *standing*: an edge on the inner ring, apex on the outer ring

Every cell is a concave surface whose height depends only on how far a point has moved
from the outer ring toward the inner one, using a quarter-ellipse profile: vertical where
it springs, horizontal at the top. Neighbouring cells therefore meet exactly along shared
edges but with a crease, which gives the faceted look. A short vertical riser along each
ring separates one tier from the next.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from persian_light.geometry import Array

CellKind = Literal["hanging", "standing"]


@dataclass(frozen=True)
class MuqarnasSpec:
    radius: float = 2.0  # plan radius of the niche (half its opening width), m
    spring: float = 3.0  # height where the hood springs from the niche walls, m
    tiers: int = 6
    segments: int = 8  # cells per tier along the half-ring
    curve_height: float = 0.38  # rise of each tier's curved cells, m
    riser_height: float = 0.14  # vertical step between tiers, m
    crown_fraction: float = 0.18  # radius of the flat crown, as a fraction of radius
    subdivisions: int = 6  # mesh resolution per cell edge

    @property
    def tier_height(self) -> float:
        return self.curve_height + self.riser_height

    @property
    def crown_height(self) -> float:
        return self.spring + self.tiers * self.tier_height


@dataclass(frozen=True, eq=False)
class Ring:
    index: int
    radius: float
    angles: Array  # increasing, from π to 2π

    @property
    def points(self) -> Array:
        return self.radius * np.column_stack([np.cos(self.angles), np.sin(self.angles)])


@dataclass(frozen=True, eq=False)
class Cell:
    tier: int
    kind: CellKind
    # hanging: (outer a, outer b, inner apex); standing: (inner a, inner b, outer apex)
    plan: Array = field(repr=False)


def rings(spec: MuqarnasSpec) -> list[Ring]:
    """Rings 0 … tiers, from the niche wall (ring 0) to the crown edge (last ring)."""
    out = []
    step = math.pi / spec.segments
    for i in range(spec.tiers + 1):
        r = spec.radius * (1 - (1 - spec.crown_fraction) * i / spec.tiers)
        if i % 2 == 0:
            angles = math.pi + step * np.arange(spec.segments + 1)
        else:
            mids = math.pi + step * (np.arange(spec.segments) + 0.5)
            angles = np.concatenate([[math.pi], mids, [2 * math.pi]])
        out.append(Ring(i, r, angles))
    return out


def band_heights(spec: MuqarnasSpec, tier: int) -> tuple[float, float]:
    """(bottom, top) of the curved cells in a tier; the riser then climbs to the next tier."""
    lo = spec.spring + tier * spec.tier_height
    return lo, lo + spec.curve_height


def plan_cells(spec: MuqarnasSpec) -> list[Cell]:
    """Zip each pair of neighbouring rings into hanging and standing cells."""
    rs = rings(spec)
    cells: list[Cell] = []
    for tier in range(spec.tiers):
        outer, inner = rs[tier], rs[tier + 1]
        O, I = outer.points, inner.points  # noqa: E741
        i = j = 0
        while i < len(O) - 1 or j < len(I) - 1:
            take_outer = j == len(I) - 1 or (
                i < len(O) - 1 and outer.angles[i + 1] <= inner.angles[j + 1]
            )
            if take_outer:
                cells.append(Cell(tier, "hanging", np.array([O[i], O[i + 1], I[j]])))
                i += 1
            else:
                cells.append(Cell(tier, "standing", np.array([I[j], I[j + 1], O[i]])))
                j += 1
    return cells


def _dist_to_line(p: Array, a: Array, b: Array) -> Array:
    d = b - a
    return np.abs(d[0] * (p[..., 1] - a[1]) - d[1] * (p[..., 0] - a[0])) / math.hypot(*d)


def rise(cell: Cell, points: Array) -> Array:
    """Fraction 0…1 of the way from the outer ring to the inner ring, for plan points."""
    a, b, apex = cell.plan
    t = _dist_to_line(points, a, b) / _dist_to_line(apex, a, b)
    t = np.clip(t, 0.0, 1.0)
    return t if cell.kind == "hanging" else 1.0 - t


def profile(t: Array) -> Array:
    """Quarter ellipse: vertical tangent at t = 0, horizontal at t = 1."""
    return np.sqrt(np.clip(1.0 - (1.0 - t) ** 2, 0.0, 1.0))


def cell_height(spec: MuqarnasSpec, cell: Cell, points: Array) -> Array:
    lo, _ = band_heights(spec, cell.tier)
    return lo + spec.curve_height * profile(rise(cell, points))


# --------------------------------------------------------------------------- mesh

PartName = Literal["hood", "riser", "wall", "crown"]
COLORS: dict[str, str] = {
    "hanging": "#f1e8d6",  # plaster
    "standing": "#8fd0cc",  # pale turquoise tile
    "riser": "#1b3a8c",  # lapis
    "wall": "#d9cbb0",
    "crown": "#e9a23b",  # gilded
}


@dataclass(frozen=True, eq=False)
class Mesh:
    """Triangle mesh in plan coordinates (z up). Faces are oriented toward the viewer."""

    vertices: Array  # (n, 3)
    faces: np.ndarray  # (m, 3) int
    colors: np.ndarray  # (n, 4) uint8, sRGB
    face_parts: list[str]  # PartName for muqarnas; other generators use their own names


class _Builder:
    def __init__(self) -> None:
        self.v: list[Array] = []
        self.f: list[tuple[int, int, int]] = []
        self.c: list[str] = []
        self.parts: list[str] = []

    def add(
        self, verts: Array, tris: list[tuple[int, int, int]], color: str, part: PartName, facing
    ) -> None:
        base = len(self.v)
        self.v.extend(verts)
        self.c.extend([color] * len(verts))
        for a, b, c in tris:
            n = np.cross(verts[b] - verts[a], verts[c] - verts[a])
            centre = (verts[a] + verts[b] + verts[c]) / 3
            if np.dot(n, facing(centre)) < 0:
                b, c = c, b
            self.f.append((base + a, base + b, base + c))
            self.parts.append(part)

    def build(self) -> Mesh:
        def rgba(h: str) -> list[int]:
            v = int(h[1:], 16)
            return [(v >> 16) & 255, (v >> 8) & 255, v & 255, 255]

        return Mesh(
            np.array(self.v, dtype=float),
            np.array(self.f, dtype=np.int64),
            np.array([rgba(h) for h in self.c], dtype=np.uint8),
            self.parts,
        )


def _down(_: Array) -> Array:
    return np.array([0.0, 0.0, -1.0])


def _toward_axis(p: Array) -> Array:
    """Horizontal direction from a point toward the niche's vertical axis."""
    return np.array([-p[0], -p[1], 0.0])


def _subdivided_triangle(n: int) -> tuple[np.ndarray, list[tuple[int, int, int]]]:
    """Barycentric (u, v) grid points and triangles for one triangle split n times per edge."""
    idx: dict[tuple[int, int], int] = {}
    uv = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            idx[(i, j)] = len(uv)
            uv.append((i / n, j / n))
    tris = []
    for i in range(n):
        for j in range(n - i):
            tris.append((idx[(i, j)], idx[(i + 1, j)], idx[(i, j + 1)]))
            if i + j < n - 1:
                tris.append((idx[(i + 1, j)], idx[(i + 1, j + 1)], idx[(i, j + 1)]))
    return np.array(uv), tris


def _quad(a: Array, b: Array, z0: float, z1: float) -> Array:
    return np.array([[*a, z0], [*b, z0], [*b, z1], [*a, z1]])


def build_mesh(spec: MuqarnasSpec) -> Mesh:
    bld = _Builder()
    uv, tris = _subdivided_triangle(spec.subdivisions)

    for cell in plan_cells(spec):
        p0, p1, p2 = cell.plan
        plan = p0 + np.outer(uv[:, 0], p1 - p0) + np.outer(uv[:, 1], p2 - p0)
        z = cell_height(spec, cell, plan)
        bld.add(np.column_stack([plan, z]), tris, COLORS[cell.kind], "hood", _down)

    rs = rings(spec)
    quad_tris = [(0, 1, 2), (0, 2, 3)]
    for ring in rs[1:]:
        _, top_below = band_heights(spec, ring.index - 1)
        z_next = spec.spring + ring.index * spec.tier_height
        pts = ring.points
        for a, b in zip(pts[:-1], pts[1:], strict=True):
            bld.add(
                _quad(a, b, top_below, z_next), quad_tris, COLORS["riser"], "riser", _toward_axis
            )

    wall = rs[0].points
    for a, b in zip(wall[:-1], wall[1:], strict=True):
        bld.add(_quad(a, b, 0.0, spec.spring), quad_tris, COLORS["wall"], "wall", _toward_axis)

    crown = rs[-1].points
    verts = np.vstack(
        [
            [[0.0, 0.0, spec.crown_height]],
            np.column_stack([crown, np.full(len(crown), spec.crown_height)]),
        ]
    )
    fan = [(0, k, k + 1) for k in range(1, len(crown))]
    bld.add(verts, fan, COLORS["crown"], "crown", _down)

    return bld.build()


def opening_outline(mesh: Mesh, eps: float = 1e-9) -> Array:
    """The niche's front opening as a closed polygon in (x, height), from the mesh itself.

    The opening is the section of the mesh by the plane y = 0: up one jamb, along the
    stepped hood profile, and down the other jamb. Walking it left to right, heights rise
    at each riser on the left half and fall on the right half.
    """
    v = mesh.vertices[np.abs(mesh.vertices[:, 1]) < eps]
    pts = {(round(float(x), 9), round(float(z), 9)) for x, _, z in v}
    left = sorted((p for p in pts if p[0] < 0), key=lambda p: (p[0], p[1]))
    mid = sorted(p for p in pts if p[0] == 0)[-1:]  # the crown's centre
    right = sorted((p for p in pts if p[0] > 0), key=lambda p: (p[0], -p[1]))
    return np.array(left + mid + right)
