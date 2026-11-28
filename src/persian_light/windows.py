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


Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class WallPlane:
    """Where a wall's 2D coordinates sit in the world.

    Wall point (x, y) is at ``origin + x·u + y·v``. ``u`` and ``v`` are orthonormal, with
    ``u`` running to the right as seen from inside the room and ``v`` up, so the normal
    ``u × v`` points into the room.
    """

    origin: Vec3
    u: Vec3
    v: Vec3

    @property
    def normal(self) -> Vec3:
        n = np.cross(self.u, self.v)
        return (float(n[0]), float(n[1]), float(n[2]))

    def to_world(self, x: float, y: float) -> Vec3:
        p = np.asarray(self.origin) + x * np.asarray(self.u) + y * np.asarray(self.v)
        return (float(p[0]), float(p[1]), float(p[2]))


# The prototype's south wall at z = -6, seen from inside (looking south, toward -z).
SOUTH_WALL = WallPlane(origin=(0.0, 0.0, -6.0), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0))


@dataclass(frozen=True)
class GlassPanel:
    """A rectangle on a wall (metres, in the wall's coordinates) holding arch windows."""

    x0: float
    x1: float
    y0: float
    y1: float
    windows: tuple[ArchWindow, ...]
    wall: WallPlane = SOUTH_WALL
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


# The prototype's south wall: three 4 m arches, sills at 1.2 m, springline at 3.6 m.
GLASS_HALL_PANEL = GlassPanel(
    x0=-7.5,
    x1=7.5,
    y0=1.0,
    y1=6.5,
    windows=tuple(ArchWindow(x, 1.2, 4.0, 3.6) for x in (-5.0, 0.0, 5.0)),
)
