"""Vaulted bays: a grid of bays, each roofed by a domical vault on pointed arches.

This is how the winter prayer hall of Nasir al-Mulk (Shiraz) is covered: columns stand at
the grid's inner intersections, pointed arches spring from them along every bay edge, and
each bay is closed by a shallow vault. No dome.

World coordinates: metres, y up, north = +z; the grid lies on the floor plan (x, z).

Arches are two-centred, the same family as the arched windows (``windows.ArchWindow``):
for a span ``s``, both arcs have radius ``ARCH_RADIUS·s`` and their centres sit on the
springing line, each on the far side of the midpoint, so the arcs meet in a point.

Each vault is a smooth surface whose edges are exactly the four arches around its bay. If
``A`` and ``B`` are the rises of the arches through a point, measured along x and z, its
height above the springing line is ``A + B − A·B/k``: along an edge one of them is zero,
so the surface meets that arch exactly, and ``k`` is chosen so the crown rises
``crown_lift`` above the higher of the bay's two arches.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from persian_light.muqarnas import Mesh

ARCH_RADIUS = 0.7  # arc radius as a fraction of the span (as in windows.ArchWindow)

COLORS = {
    "vault": "#ece0cc",  # lime plaster
    "arch": "#c98a7e",  # rose tile, as in the Pink Mosque
    "soffit": "#2f5d9e",  # blue tile on the underside of each arch
}


def arch_rise(span: float, offset: float) -> float:
    """Height of a pointed arch above its springing line, at ``offset`` from the midpoint."""
    r = ARCH_RADIUS * span
    c = r - span / 2  # each arc's centre, on the far side of the midpoint
    d = min(abs(offset), span / 2)
    return math.sqrt(max(r * r - (d + c) ** 2, 0.0))


@dataclass(frozen=True)
class BayGrid:
    """Bays between consecutive grid lines ``xs`` (along x) and ``zs`` (along z)."""

    xs: tuple[float, ...]
    zs: tuple[float, ...]
    spring: float  # height where the arches spring: the top of the columns and walls
    crown_lift: float = 0.6  # how far each crown rises above the bay's higher arch
    rib_width: float = 0.5  # width of the arches between bays
    rib_depth: float = 0.25  # how far an arch hangs below the vaults at its apex

    def bays(self) -> list[tuple[float, float, float, float]]:
        """(x0, x1, z0, z1) for every bay."""
        return [
            (x0, x1, z0, z1)
            for x0, x1 in zip(self.xs[:-1], self.xs[1:], strict=True)
            for z0, z1 in zip(self.zs[:-1], self.zs[1:], strict=True)
        ]

    def columns(self) -> list[tuple[float, float]]:
        """Plan positions where interior grid lines cross: where the columns stand."""
        return [(x, z) for x in self.xs[1:-1] for z in self.zs[1:-1]]

    def bay_at(self, x: float, z: float) -> tuple[float, float, float, float]:
        i = int(np.clip(np.searchsorted(self.xs, x) - 1, 0, len(self.xs) - 2))
        j = int(np.clip(np.searchsorted(self.zs, z) - 1, 0, len(self.zs) - 2))
        return self.xs[i], self.xs[i + 1], self.zs[j], self.zs[j + 1]

    def height(self, x: float, z: float) -> float:
        """Height of the vault surface above the point (x, z)."""
        x0, x1, z0, z1 = self.bay_at(x, z)
        sx, sz = x1 - x0, z1 - z0
        a = arch_rise(sx, x - (x0 + x1) / 2)
        b = arch_rise(sz, z - (z0 + z1) / 2)
        a0, b0 = arch_rise(sx, 0), arch_rise(sz, 0)
        crown = max(a0, b0) + self.crown_lift
        k = a0 * b0 / (a0 + b0 - crown)
        return self.spring + a + b - a * b / k

    def crown(self) -> float:
        """The highest point of any vault."""
        return max(self.height((x0 + x1) / 2, (z0 + z1) / 2) for x0, x1, z0, z1 in self.bays())


def build_vaults(grid: BayGrid, n: int = 24) -> Mesh:
    """Vaults over every bay plus the arches between bays, as one mesh.

    Vertices are in plan coordinates (x, −z, height) so the glTF exporter's plan-to-y-up
    rotation puts them back at world (x, height, z).
    """
    verts: list[list[float]] = []
    faces: list[list[int]] = []
    colors: list[str] = []
    parts: list[str] = []

    def add_quad_grid(points: np.ndarray, part: str, down: bool) -> None:
        """points: (rows, cols, 3) world (x, y, z). Faces point down if ``down``, else sideways
        toward +normal of the grid's winding (callers order rows/cols accordingly)."""
        rows, cols, _ = points.shape
        base = len(verts)
        for p in points.reshape(-1, 3):
            verts.append([p[0], -p[2], p[1]])
            colors.append(COLORS[part])
        for i in range(rows - 1):
            for j in range(cols - 1):
                a = base + i * cols + j
                b, c, d = a + 1, a + cols + 1, a + cols
                for tri in ((a, b, c), (a, c, d)):
                    if down:
                        p0, p1, p2 = (np.array(verts[k]) for k in tri)
                        if np.cross(p1 - p0, p2 - p0)[2] > 0:  # plan z up: flip to face down
                            tri = (tri[0], tri[2], tri[1])
                    faces.append(list(tri))
                    parts.append(part)

    # Vaults.
    for x0, x1, z0, z1 in grid.bays():
        xs = np.linspace(x0, x1, n + 1)
        zs = np.linspace(z0, z1, n + 1)
        pts = np.array([[[x, grid.height(x, z), z] for x in xs] for z in zs])
        add_quad_grid(pts, "vault", down=True)

    # Arches along interior grid lines: a soffit strip under the crease between two vaults,
    # and a face on each side running up to the vault surface.
    half = grid.rib_width / 2
    for axis, lines, spans in (("x", grid.xs[1:-1], grid.zs), ("z", grid.zs[1:-1], grid.xs)):
        for line in lines:
            for s0, s1 in zip(spans[:-1], spans[1:], strict=True):
                ts = np.linspace(s0, s1, n + 1)
                mid, span = (s0 + s1) / 2, s1 - s0

                def world(
                    t: float, across: float, y: float, axis: str = axis, line: float = line
                ) -> list[float]:
                    # axis "x": the arch lies in the plane x = line and runs along z.
                    return [line + across, y, t] if axis == "x" else [t, y, line + across]

                soffit = [
                    grid.spring + max(arch_rise(span, t - mid) - grid.rib_depth, 0.0) for t in ts
                ]
                strip = np.array(
                    [
                        [world(t, -half, y), world(t, half, y)]
                        for t, y in zip(ts, soffit, strict=True)
                    ]
                )
                add_quad_grid(strip, "soffit", down=True)
                for side in (-half, half):
                    top = []
                    for t in ts:
                        px, _, pz = world(t, side, 0.0)
                        top.append(grid.height(px, pz))
                    face = np.array(
                        [
                            [world(t, side, y0), world(t, side, y1)]
                            for t, y0, y1 in zip(ts, soffit, top, strict=True)
                        ]
                    )
                    add_quad_grid(face, "arch", down=False)

    def rgba(h: str) -> list[int]:
        v = int(h[1:], 16)
        return [(v >> 16) & 255, (v >> 8) & 255, v & 255, 255]

    return Mesh(
        np.array(verts, dtype=float),
        np.array(faces, dtype=np.int64),
        np.array([rgba(c) for c in colors], dtype=np.uint8),
        parts,
    )
