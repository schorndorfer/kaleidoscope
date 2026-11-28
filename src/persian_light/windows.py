"""Window openings in world units (metres, y up), matching the Glass Hall layout."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from shapely.geometry import Polygon

from persian_light.geometry import Array


@dataclass(frozen=True)
class ArchWindow:
    """A pointed (two-centred) arch: straight jambs up to ``spring``, then two arcs.

    Each arc is centred 0.2·width from the axis at spring height, with radius 0.7·width,
    which gives an apex about 0.67·width above the springline.
    """

    center_x: float
    bottom: float
    width: float
    spring: float

    @property
    def apex(self) -> float:
        return self.spring + math.sqrt(0.7**2 - 0.2**2) * self.width

    def outline(self, segments: int = 32) -> Array:
        cx, w, ys = self.center_x, self.width, self.spring
        r = 0.7 * w
        top = math.atan2(self.apex - ys, 0.2 * w)  # angle of the apex seen from either centre
        left = [
            (cx + 0.2 * w + r * math.cos(t), ys + r * math.sin(t))
            for t in np.linspace(math.pi, math.pi - top, segments)
        ]
        right = [
            (cx - 0.2 * w + r * math.cos(t), ys + r * math.sin(t))
            for t in np.linspace(top, 0.0, segments)
        ]
        pts = [(cx - w / 2, self.bottom), *left, *right[1:], (cx + w / 2, self.bottom)]
        return np.array(pts)

    def polygon(self, segments: int = 32) -> Polygon:
        return Polygon(self.outline(segments))


@dataclass(frozen=True)
class GlassPanel:
    """A rectangle on a wall (metres, in the wall's coordinates) holding arch windows.

    Which wall it is on, and so where it is in the world, is up to the layout.
    """

    x0: float
    x1: float
    y0: float
    y1: float
    windows: tuple[ArchWindow, ...]
    px_per_m: int = 100

    @property
    def size_px(self) -> tuple[int, int]:
        return round((self.x1 - self.x0) * self.px_per_m), round(
            (self.y1 - self.y0) * self.px_per_m
        )

    def to_px(self, pts: Array) -> Array:
        """World (x, y) → image pixels (x right, y down)."""
        p = np.asarray(pts, dtype=float)
        return np.column_stack(
            [(p[:, 0] - self.x0) * self.px_per_m, (self.y1 - p[:, 1]) * self.px_per_m]
        )


# The Glass Hall's east wall (28 m, wall x = world z): seven orosi doors, one per bay, as in
# the winter hall of Nasir al-Mulk. Each is 2.8 m wide, from just above the floor, with a
# pointed head; dimensions are estimates.
GLASS_HALL_PANEL = GlassPanel(
    x0=-14.0,
    x1=14.0,
    y0=0.0,
    y1=5.4,
    windows=tuple(ArchWindow(-12.0 + 4.0 * i, 0.15, 2.8, 3.3) for i in range(7)),
)
