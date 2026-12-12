"""Glass panels: a rectangle of glass on a wall, holding one or more windows."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
from shapely.geometry import Polygon

from persian_light.core.geometry import Array


class Window(Protocol):
    """A window opening in wall coordinates (metres), of any shape. One that is symmetric can have
    a ``center_x`` field, its axis: ``core.frame`` then mirrors it by moving it."""

    def outline(self, segments: int = 32) -> Array: ...

    def polygon(self, segments: int = 32) -> Polygon: ...


@dataclass(frozen=True)
class GlassPanel:
    """A rectangle on a wall (metres, in the wall's coordinates) holding windows.

    Which wall it is on, and so where it is in the world, is up to the layout. The windows
    can be any shape a world defines (Persian pointed arches, Gothic lancets, ...).
    Extend the glass past each opening so oblique sunlight cannot slip between
    the wall and the offset pane. Allow at least the plane separation times the
    tangent of the largest incidence angle from the wall normal.
    """

    x0: float
    x1: float
    y0: float
    y1: float
    windows: tuple[Window, ...]
    px_per_m: int = 100
    doors: tuple[int, ...] = ()  # indices of windows that are open doorways: no glass
    # How its windows are framed: "arch" (a frame round each, and a transom at its spring),
    # or a world's own carpentry (persia: "orosi", glass.py).
    frame: str = "arch"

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
