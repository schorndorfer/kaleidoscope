"""Muqarnas: a stepped, corbelled vault built from tiers of small concave cells.

This is the milestone 1.2 spike: a half-dome hood over a polygonal niche, generated from
a 2D cell plan, the way medieval builders recorded muqarnas on plaster plans (e.g. the
Takht-i Sulayman plate).

Plan coordinates are metres with z up. The niche opens toward +y: its front edge lies on
y = 0 and its back wall curves around behind it (y ≤ 0). Concentric half-rings shrink
toward the front centre as the tiers rise, so the hood is lowest at the back wall and
highest at its crown above the opening, like a semi-dome.

Each ring has its own number of segments and may be turned half a segment
(``MuqarnasSpec.ring_plan``). The band between ring i (outer, lower) and ring i+1 (inner,
higher) is divided into cells whose corners lie on the two rings, and the cell shapes
follow from how the rings line up, echoing the elements al-Kāshī names in his 15th-century
account of muqarnas (via Dold-Samplonius and Harmsen):

- turned half a step: triangles, *hanging* (an edge on the outer ring, apex on the inner)
  and *standing* (an edge on the inner ring, apex on the outer), like half-squares and
  half-rhombi;
- aligned, same count: four-sided *square* cells;
- aligned, inner ring doubled: five-sided *jug* cells (two corners below, three above);
- aligned, inner ring halved: *inverted jug* cells (three below, two above).

Our rings are concentric, so these are radial versions of al-Kāshī's grid elements, not
exact copies; almonds and bipeds would need plans on a true 45° grid.

Every cell is a concave surface. A point's *rise* (0 on the outer ring, 1 on the inner) is
interpolated from the cell's corners with mean value coordinates, which are linear along
each edge, so neighbouring cells meet exactly; the height then follows a quarter-ellipse
profile of the rise: vertical where it springs, horizontal at the top. Cells meet with a
crease, which gives the faceted look. A short vertical riser along each ring separates one
tier from the next.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import numpy as np

from persian_light.core.geometry import Array
from persian_light.core.mesh import Mesh

CellKind = Literal["hanging", "standing", "square", "jug", "inverted jug", "polygon"]
# Cell kind from (corners on the outer ring, corners on the inner ring).
KINDS: dict[tuple[int, int], CellKind] = {
    (2, 1): "hanging",
    (1, 2): "standing",
    (2, 2): "square",
    (2, 3): "jug",
    (3, 2): "inverted jug",
}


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
    # The rings from the wall to the crown: (segments, turn) for each of the tiers + 1 rings,
    # where turn 0.5 rotates a ring by half a segment. By default every ring has
    # ``segments`` and alternate rings are turned, which makes every tier triangles.
    ring_plan: tuple[tuple[int, float], ...] | None = None

    def __post_init__(self) -> None:
        if self.ring_plan is not None:
            if len(self.ring_plan) != self.tiers + 1:
                raise ValueError("ring_plan needs one (segments, turn) per ring: tiers + 1")
            if any(n < 1 or t not in (0, 0.5) for n, t in self.ring_plan):
                raise ValueError("ring_plan: segments ≥ 1 and turn 0 or 0.5")

    def ring_layout(self) -> list[tuple[int, float]]:
        if self.ring_plan is not None:
            return list(self.ring_plan)
        return [(self.segments, 0.5 * (i % 2)) for i in range(self.tiers + 1)]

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
    # Corners, counter-clockwise. Triangles: hanging (outer a, outer b, inner apex), standing
    # (inner a, inner b, outer apex). Others: outer corners by angle, then inner corners back.
    plan: Array = field(repr=False)
    levels: Array = field(repr=False)  # per corner: 0 on the outer ring, 1 on the inner


def rings(spec: MuqarnasSpec) -> list[Ring]:
    """Rings 0 … tiers, from the niche wall (ring 0) to the crown edge (last ring)."""
    out = []
    for i, (segments, turn) in enumerate(spec.ring_layout()):
        r = spec.radius * (1 - (1 - spec.crown_fraction) * i / spec.tiers)
        step = math.pi / segments
        if turn == 0:
            angles = math.pi + step * np.arange(segments + 1)
        else:  # the ends stay on the opening line; the joints move half a step
            mids = math.pi + step * (np.arange(segments) + 0.5)
            angles = np.concatenate([[math.pi], mids, [2 * math.pi]])
        out.append(Ring(i, r, angles))
    return out


def band_heights(spec: MuqarnasSpec, tier: int) -> tuple[float, float]:
    """(bottom, top) of the curved cells in a tier; the riser then climbs to the next tier."""
    lo = spec.spring + tier * spec.tier_height
    return lo, lo + spec.curve_height


def plan_cells(spec: MuqarnasSpec) -> list[Cell]:
    """Divide each band between neighbouring rings into cells.

    Angles that both rings share are *anchors*. Between two anchors, if either ring has
    just the two anchor corners, the span is one cell (square, jug or inverted jug);
    otherwise the rings are offset there and the span is zipped into triangles.
    """
    rs = rings(spec)
    cells: list[Cell] = []
    for tier in range(spec.tiers):
        outer, inner = rs[tier], rs[tier + 1]
        anchors = [a for a in outer.angles if np.isclose(inner.angles, a, atol=1e-12).any()]
        for a0, a1 in zip(anchors[:-1], anchors[1:], strict=True):
            oi = np.flatnonzero((outer.angles >= a0 - 1e-12) & (outer.angles <= a1 + 1e-12))
            ii = np.flatnonzero((inner.angles >= a0 - 1e-12) & (inner.angles <= a1 + 1e-12))
            if min(len(oi), len(ii)) == 2:
                plan = np.vstack([outer.points[oi], inner.points[ii][::-1]])
                levels = np.array([0] * len(oi) + [1] * len(ii))
                cells.append(Cell(tier, KINDS.get((len(oi), len(ii)), "polygon"), plan, levels))
            else:
                cells += _zip(tier, outer, inner, oi, ii)
    return cells


def _zip(tier: int, outer: Ring, inner: Ring, oi: np.ndarray, ii: np.ndarray) -> list[Cell]:
    """Triangles between offset stretches of two rings, walking both by angle."""
    O, I, Oa, Ia = outer.points[oi], inner.points[ii], outer.angles[oi], inner.angles[ii]  # noqa: E741
    cells = []
    i = j = 0
    while i < len(O) - 1 or j < len(I) - 1:
        take_outer = j == len(I) - 1 or (i < len(O) - 1 and Oa[i + 1] <= Ia[j + 1])
        if take_outer:
            plan, levels, kind = np.array([O[i], O[i + 1], I[j]]), [0, 0, 1], "hanging"
            i += 1
        else:
            plan, levels, kind = np.array([I[j], I[j + 1], O[i]]), [1, 1, 0], "standing"
            j += 1
        cells.append(Cell(tier, kind, plan, np.array(levels)))
    return cells


def _dist_to_line(p: Array, a: Array, b: Array) -> Array:
    d = b - a
    return np.abs(d[0] * (p[..., 1] - a[1]) - d[1] * (p[..., 0] - a[0])) / math.hypot(*d)


def rise(cell: Cell, points: Array) -> Array:
    """Fraction 0…1 of the way from the outer ring to the inner ring, for plan points."""
    if len(cell.plan) == 3:
        # A triangle's mean value coordinates are its barycentric ones: the apex's share is
        # its distance ratio from the opposite edge.
        a, b, apex = cell.plan
        t = _dist_to_line(points, a, b) / _dist_to_line(apex, a, b)
        t = np.clip(t, 0.0, 1.0)
        return t if cell.levels[2] == 1 else 1.0 - t
    return np.clip(mean_value(cell.plan, points) @ cell.levels, 0.0, 1.0)


def mean_value(polygon: Array, points: Array, eps: float = 1e-12) -> Array:
    """Mean value coordinates (Floater) of plan points in a polygon: shape (..., corners).

    Smooth inside any simple polygon, convex or not (jug cells have one slightly reflex
    corner), and linear along each edge, so two cells sharing an edge agree there. They sum
    to one and reproduce linear functions. Points on an edge get the linear interpolation of
    its two corners directly.
    """
    v = np.asarray(polygon, dtype=float)
    n = len(v)
    p = np.asarray(points, dtype=float).reshape(-1, 2)
    s_ = v[None, :, :] - p[:, None, :]  # corner i seen from each point
    r = np.linalg.norm(s_, axis=2)
    s1 = np.roll(s_, -1, axis=1)
    r1 = np.roll(r, -1, axis=1)
    area2 = s_[..., 0] * s1[..., 1] - s_[..., 1] * s1[..., 0]  # twice the signed area
    dot = np.einsum("pij,pij->pi", s_, s1)
    scale = max(1.0, float(np.abs(v).max()))
    on_edge = (np.abs(area2) <= eps * scale * scale) & (dot <= eps * scale * scale)
    edge = np.where(on_edge.any(axis=1), on_edge.argmax(axis=1), -1)
    lam = np.zeros((len(p), n))
    inside = edge < 0
    if inside.any():
        # tan(α_i / 2) for the angle α_i at the point between corners i and i+1
        t = area2[inside] / (r[inside] * r1[inside] + dot[inside])
        w = (np.roll(t, 1, axis=1) + t) / r[inside]
        lam[inside] = w / w.sum(axis=1, keepdims=True)
    nxt = np.roll(v, -1, axis=0)
    for k in np.flatnonzero(~inside):
        i = edge[k]
        a, b = v[i], nxt[i]
        u = np.clip(np.dot(p[k] - a, b - a) / np.dot(b - a, b - a), 0.0, 1.0)
        lam[k, i] += 1 - u
        lam[k, (i + 1) % n] += u
    return lam.reshape(*np.shape(points)[:-1], n)


def profile(t: Array) -> Array:
    """Quarter ellipse: vertical tangent at t = 0, horizontal at t = 1."""
    return np.sqrt(np.clip(1.0 - (1.0 - t) ** 2, 0.0, 1.0))


# How deeply four- and five-sided cells are hollowed (see cell_height).
HOLLOW = 0.6


def cell_height(spec: MuqarnasSpec, cell: Cell, points: Array) -> Array:
    lo, _ = band_heights(spec, cell.tier)
    h = profile(rise(cell, points))
    if len(cell.plan) > 3:
        # Neighbouring squares or jugs rise identically along their shared sides, so on their
        # own they'd merge into one smooth band. Hollow each cell upward toward its middle,
        # by a bubble that is zero on the cell's boundary: neighbours still meet exactly, but
        # each cell becomes its own scoop with a ridge where it meets the next, as in real
        # muqarnas. Scaling by (1 − h) keeps the height inside the tier.
        h = h + HOLLOW * bubble(cell.plan, points) * (1 - h)
    return lo + spec.curve_height * h


def bubble(polygon: Array, points: Array) -> Array:
    """0 on a polygon's boundary, 1 at its centroid, smooth inside: the geometric mean of the
    distances to each edge, each divided by the centroid's distance to that edge."""
    v = np.asarray(polygon, dtype=float)
    c = v.mean(axis=0)
    p = np.asarray(points, dtype=float)
    terms = []
    for a, b in zip(v, np.roll(v, -1, axis=0), strict=True):
        terms.append(_dist_to_line(p, a, b) / _dist_to_line(c, a, b))
    t = np.stack(terms)
    # Points on an edge sit ~1e-17 from it in floating point, which the root below would
    # inflate to ~1e-3; treat them as exactly on it.
    t = np.where(t < 1e-9, 0.0, t)
    return np.clip(np.prod(t, axis=0) ** (1 / len(v)), 0.0, 1.0)


# --------------------------------------------------------------------------- mesh

PartName = Literal["hood", "riser", "wall", "crown"]
COLORS: dict[str, str] = {
    "hanging": "#f1e8d6",  # plaster
    "standing": "#8fd0cc",  # pale turquoise tile
    "square": "#e7c9a1",  # ochre
    "jug": "#d79a8f",  # rose
    "inverted jug": "#c4dcd6",  # pale celadon
    "polygon": "#f1e8d6",
    "riser": "#1b3a8c",  # lapis
    "wall": "#d9cbb0",
    "crown": "#e9a23b",  # gilded
}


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


def _polygon_samples(
    polygon: Array, uv: Array, tris: list[tuple[int, int, int]]
) -> tuple[Array, list[tuple[int, int, int]]]:
    """Sample a cell as a fan of subdivided triangles from its centroid (cells are convex or
    nearly so, so the centroid sees every edge).

    Each edge is sampled exactly as a triangle cell's edge would be, so neighbours meet
    without cracks. Points shared between fan triangles are merged, so the surface shades
    smoothly inside the cell (creases stay at the cell's edges).
    """
    c = polygon.mean(axis=0)
    index: dict[tuple[float, float], int] = {}
    points: list[Array] = []
    faces: list[tuple[int, int, int]] = []
    n = len(polygon)
    for k in range(n):
        a, b = polygon[k], polygon[(k + 1) % n]
        local = c + np.outer(uv[:, 0], a - c) + np.outer(uv[:, 1], b - c)
        ids = []
        for q in local:
            key = (round(float(q[0]), 9), round(float(q[1]), 9))
            if key not in index:
                index[key] = len(points)
                points.append(q)
            ids.append(index[key])
        faces += [(ids[i], ids[j], ids[m]) for i, j, m in tris]
    return np.array(points), faces


def _quad(a: Array, b: Array, z0: float, z1: float) -> Array:
    return np.array([[*a, z0], [*b, z0], [*b, z1], [*a, z1]])


def build_mesh(spec: MuqarnasSpec) -> Mesh:
    bld = _Builder()
    uv, tris = _subdivided_triangle(spec.subdivisions)

    for cell in plan_cells(spec):
        if len(cell.plan) == 3:
            p0, p1, p2 = cell.plan
            plan = p0 + np.outer(uv[:, 0], p1 - p0) + np.outer(uv[:, 1], p2 - p0)
            faces = tris
        else:
            plan, faces = _polygon_samples(cell.plan, uv, tris)
        z = cell_height(spec, cell, plan)
        bld.add(np.column_stack([plan, z]), faces, COLORS[cell.kind], "hood", _down)

    rs = rings(spec)
    quad_tris = [(0, 1, 2), (0, 2, 3)]

    # Match the cell edges vertex for vertex. A single long riser edge
    # leaves T-junctions that can show sky after rasterization.
    def boundary(points: Array) -> Array:
        return np.vstack(
            [
                *[
                    np.linspace(a, b, spec.subdivisions, endpoint=False)
                    for a, b in zip(points[:-1], points[1:], strict=True)
                ],
                points[-1],
            ]
        )

    for ring in rs[1:]:
        _, top_below = band_heights(spec, ring.index - 1)
        z_next = spec.spring + ring.index * spec.tier_height
        pts = boundary(ring.points)
        for a, b in zip(pts[:-1], pts[1:], strict=True):
            bld.add(
                _quad(a, b, top_below, z_next), quad_tris, COLORS["riser"], "riser", _toward_axis
            )

    wall = boundary(rs[0].points)
    for a, b in zip(wall[:-1], wall[1:], strict=True):
        bld.add(_quad(a, b, 0.0, spec.spring), quad_tris, COLORS["wall"], "wall", _toward_axis)

    crown = boundary(rs[-1].points)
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
