"""A dome on pendentives over a square room, with a drum pierced by a ring of windows.

The room is a square of half-width ``a`` (centre ``c`` in plan). One sphere of radius
``a·√2``, centred on the room at the springing height ``spring``, gives three things at
once: cut by the walls' planes it leaves a semicircular arch on top of each wall, rising
to ``spring + a`` at the wall's middle; between those arches its four corner pieces are the
*pendentives*; and at ``spring + a`` they close into a circle of radius ``a`` exactly over
the arches' crowns. On that circle stands the drum, a cylinder of radius ``a`` holding the
windows, and on the drum the dome.

The drum's windows are laid out on the drum unrolled: x is distance around it (from
angle 0, measured from +x toward +z), y is height above the drum's foot. That is the
coordinate system of its glass panel, so the same glass renderer that draws a flat window
draws the ring, and renderers wrap the texture round the cylinder.

World coordinates: metres, y up, north = +z; plan points are (x, z).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from persian_light.core.panels import GlassPanel, Window


@dataclass(frozen=True)
class Dome:
    center: tuple[float, float]  # plan (x, z) of the room's centre
    half: float  # a: half the side of the square room, and the drum's radius
    spring: float  # where the walls' arches and the pendentives spring
    drum_height: float
    windows: tuple[Window, ...]  # in the drum's unrolled coordinates (see module docstring)
    rise: float | None = None  # the dome's height above the drum; None: a hemisphere
    oculus: float = 0.0  # radius of an open eye at the crown (a bath's lantern); 0: closed

    @property
    def drum_foot(self) -> float:
        return self.spring + self.half

    @property
    def drum_top(self) -> float:
        return self.drum_foot + self.drum_height

    @property
    def dome_rise(self) -> float:
        return self.half if self.rise is None else self.rise

    @property
    def crown(self) -> float:
        return self.drum_top + self.dome_rise

    @property
    def circumference(self) -> float:
        return 2 * math.pi * self.half

    def panel(self, px_per_m: int = 100) -> GlassPanel:
        """The drum unrolled, as a glass panel: x round the drum, y up from its foot."""
        return GlassPanel(
            0.0, self.circumference, 0.0, self.drum_height, self.windows, px_per_m=px_per_m
        )

    def pendentive_height(self, x: float, z: float) -> float:
        """Height of the pendentive sphere over plan point (x, z), inside the square."""
        r2 = 2 * self.half**2 - (x - self.center[0]) ** 2 - (z - self.center[1]) ** 2
        return self.spring + math.sqrt(max(r2, 0.0))

    def wall_arch(self, offset: float) -> float:
        """Height of a wall's semicircular top at ``offset`` from the wall's middle."""
        return self.spring + math.sqrt(max(self.half**2 - offset**2, 0.0))

    @property
    def top_t(self) -> float:
        """How far up the dome its surface goes (``dome_point``'s t): 1 to the crown, less
        where an oculus leaves it open."""
        return (
            1.0
            if self.oculus <= 0
            else math.acos(min(self.oculus / self.half, 1.0)) / (math.pi / 2)
        )

    @property
    def oculus_rim(self) -> float:
        """The height of the oculus's rim (the crown, with none)."""
        return self.drum_top + self.dome_rise * math.sin(self.top_t * math.pi / 2)

    def dome_point(self, angle: float, t: float) -> np.ndarray:
        """A point on the dome's inner surface: ``angle`` round from +x toward +z, ``t``
        from 0 at the drum's top to 1 at the crown. A hemisphere, or (with ``rise``) an
        ellipsoid of that height."""
        phi = t * math.pi / 2
        r = self.half * math.cos(phi)
        y = self.drum_top + self.dome_rise * math.sin(phi)
        cx, cz = self.center
        return np.array([cx + r * math.cos(angle), y, cz + r * math.sin(angle)])

    def to_json(self, glass: tuple[str, ...]) -> dict:
        p = self.panel()
        return {
            "center": list(self.center),
            "radius": self.half,
            "spring": self.spring,
            "drum": {"y0": self.drum_foot, "y1": self.drum_top},
            "crown": self.crown,
            "glass": list(glass),
            "panel": {"x0": p.x0, "x1": p.x1, "y0": p.y0, "y1": p.y1},
        }
