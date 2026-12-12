"""Grids of vaulted bays: the plan, the arches along bay edges, and each vault's surface.

Columns stand at the grid's inner intersections; pointed arches spring from them along
every bay edge; each bay is closed by a smooth vault that meets its four arches exactly.
Worlds turn this into meshes in their own style (``persia.vaults``) and layouts use it
for wall outlines and columns.

World coordinates: metres, y up, north = +z; the grid lies on the floor plan (x, z).

Arches are two-centred: for a span ``s``, both arcs have radius ``ARCH_RADIUS·s`` and
their centres sit on the springing line, each on the far side of the midpoint, so the
arcs meet in a point.

If ``A`` and ``B`` are the rises of the arches through a point, measured along x and z,
the vault's height above the springing line is ``A + B − A·B/k``: along an edge one of
them is zero, so the surface meets that arch exactly, and ``k`` is chosen so the crown
rises ``crown_lift`` above the higher of the bay's two arches.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

VAULT_SEGMENTS = 24  # Shared by wall tops and the vault edges they meet.
ARCH_RADIUS = 0.7  # arc radius as a fraction of the span (as persia.windows.ArchWindow)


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
