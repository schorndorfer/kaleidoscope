"""Spiral columns: a fluted shaft that twists as it rises, on a moulded base, under a capital.

After the marble columns of Shiraz (Nasir al-Mulk's winter hall, the Vakil Mosque), whose
shafts are carved with spiral flutes. The capital flares from the round shaft to a square
impost block wide enough to receive the arches that spring from it in four directions.

The column stands at the origin, on the floor, in plan coordinates (x, y on the floor,
z up), like the muqarnas. Its shaft's cross-section is a circle with ``flutes`` shallow
grooves: radius ``radius·(1 − depth·(1 + cos(k·(θ − twist(z)))) / 2)``, so the widest
point is exactly ``radius`` and renderers can treat the column as a cylinder of that
radius when it blocks light.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from persian_light.core.mesh import Mesh, rgba

COLORS = {
    "shaft": "#e9e1d3",  # pale marble
    "base": "#cfc2ab",
    "capital": "#d8ccb6",
    "abacus": "#c98a7e",  # rose tile band where the arches land, matching the arches
}


@dataclass(frozen=True)
class ColumnSpec:
    height: float = 4.2  # floor to the top of the capital: where the arches spring
    radius: float = 0.3  # widest point of the shaft
    flutes: int = 6
    flute_depth: float = 0.12  # grooves cut this fraction of the radius deep
    turns_per_metre: float = 0.35  # how fast the flutes spiral
    base_height: float = 0.45
    base_width: float = 0.78  # square plinth
    capital_height: float = 0.62  # collar, carved bell and the square block on top
    abacus_width: float = 0.66  # wider than the arches (0.5 m) so they land on it
    abacus_height: float = 0.16

    @property
    def shaft_bottom(self) -> float:
        return self.base_height

    @property
    def shaft_top(self) -> float:
        return self.height - self.capital_height


def shaft_radius(spec: ColumnSpec, theta: np.ndarray, z: np.ndarray) -> np.ndarray:
    twist = 2 * math.pi * spec.turns_per_metre * (z - spec.shaft_bottom)
    groove = (1 + np.cos(spec.flutes * (theta - twist))) / 2  # 1 at the groove centre
    return spec.radius * (1 - spec.flute_depth * groove)


class _Builder:
    def __init__(self, colors: dict[str, str]) -> None:
        self.colors = colors
        self.v: list[np.ndarray] = []
        self.f: list[tuple[int, int, int]] = []
        self.c: list[str] = []
        self.parts: list[str] = []

    def grid(self, pts: np.ndarray, part: str, outward: bool = True) -> None:
        """A (rows, cols, 3) grid of points with columns wrapping around the axis; faces point
        away from the axis (or up/down for horizontal rings, set by row order)."""
        rows, cols, _ = pts.shape
        base = len(self.v)
        self.v.extend(pts.reshape(-1, 3))
        self.c.extend([self.colors[part]] * (rows * cols))
        for i in range(rows - 1):
            for j in range(cols):
                a = base + i * cols + j
                b = base + i * cols + (j + 1) % cols
                c, d = b + cols, a + cols
                tris = ((a, b, c), (a, c, d)) if outward else ((a, c, b), (a, d, c))
                self.f.extend(tris)
                self.parts.extend([part, part])

    def shade(self, start: int, factors: np.ndarray, part: str) -> None:
        """Darken or lighten the vertices from ``start`` on by ``factors`` (one each): carved
        hollows in shadow, raised work catching light."""
        base = np.array(rgba(self.colors[part])[:3], float)
        for i, f in enumerate(np.ravel(factors)):
            c = np.clip(base * f, 0, 255).round().astype(int)
            self.c[start + i] = "#{:02x}{:02x}{:02x}".format(*c)

    def box(self, half: float, z0: float, z1: float, part: str) -> None:
        """A square block centred on the axis, sides and top (the bottom is never seen)."""
        corners = [(-half, -half), (half, -half), (half, half), (-half, half)]
        for k in range(4):
            (x0, y0), (x1, y1) = corners[k], corners[(k + 1) % 4]
            quad = [(x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)]
            self._quad(quad, part)
        self._quad([(x, y, z1) for x, y in corners], part)

    def _quad(self, quad: list[tuple[float, float, float]], part: str) -> None:
        base = len(self.v)
        self.v.extend(np.array(q, dtype=float) for q in quad)
        self.c.extend([self.colors[part]] * 4)
        self.f.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
        self.parts.extend([part, part])

    def build(self) -> Mesh:

        return Mesh(
            np.array(self.v, dtype=float),
            np.array(self.f, dtype=np.int64),
            np.array([rgba(c) for c in self.c], dtype=np.uint8),
            self.parts,
        )


def _lathe(profile: list[tuple[float, float]], segments: int) -> np.ndarray:
    """Rings of (radius, z) swept around the axis: (len(profile), segments, 3)."""
    theta = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    return np.array([[(r * math.cos(t), r * math.sin(t), z) for t in theta] for r, z in profile])


def build_column(
    spec: ColumnSpec | None = None,
    segments: int = 48,
    rows: int = 64,
    colors: dict[str, str] | None = None,
) -> Mesh:
    """A column standing on the origin. ``colors`` replaces parts' colours (``COLORS``)."""
    s = spec or ColumnSpec()
    b = _Builder({**COLORS, **(colors or {})})

    # Base: a square plinth, then a round torus moulding up to the shaft.
    plinth_top = s.base_height * 0.45
    b.box(s.base_width / 2, 0.0, plinth_top, "base")
    torus = [
        (
            s.radius * (1.18 + 0.12 * math.sin(math.pi * t)),
            plinth_top + t * (s.base_height - plinth_top),
        )
        for t in np.linspace(0, 1, 9)
    ]
    b.grid(_lathe([(s.base_width / 2 * 0.98, plinth_top), *torus], segments), "base")
    b.grid(_lathe([torus[-1], (s.radius, s.shaft_bottom)], segments), "base")

    # Shaft: spiral flutes.
    theta = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    zs = np.linspace(s.shaft_bottom, s.shaft_top, rows + 1)
    tt, zz = np.meshgrid(theta, zs)
    rr = shaft_radius(s, tt, zz)
    b.grid(np.stack([rr * np.cos(tt), rr * np.sin(tt), zz], axis=-1), "shaft")

    # Capital: a moulded collar, then a bell carved with acanthus leaves (``_acanthus``),
    # under the square block the arches land on.
    abacus_bottom = s.height - s.abacus_height
    _acanthus(b, s, abacus_bottom)
    b.box(s.abacus_width / 2, abacus_bottom, s.height, "abacus")

    return b.build()


def _acanthus(b: _Builder, s: ColumnSpec, top: float) -> None:
    """The capital, after the acanthus capitals of the Vakil Mosque's spiral columns in Shiraz
    (each "a capital of acanthus leaves"; Wikipedia, "Vakil Mosque"): over the shaft a collar
    of two rounded rings (an astragal and a smaller fillet); then a bell flaring toward the
    block, clad in two tiers of upright leaves, the upper set between the lower. Each leaf
    swells from the bell, broad and lobed along its edges, a groove down its midrib, and
    its tip curls outward and droops. One lathed skin, its radius carved: so it stays closed
    and seen from outside. Hollows are shaded darker, leaf tips lighter."""
    segs, rows = 128, 72
    z0 = s.shaft_top
    collar = 0.07
    flare_top = s.abacus_width / 2 * 0.9
    theta = np.linspace(0, 2 * math.pi, segs, endpoint=False)
    z = z0 + np.linspace(0, top - z0, rows + 1)
    tt, zz = np.meshgrid(theta, z)
    h = zz - z0
    # The bell under the leaves: the shaft's radius, flaring to under the block's edge.
    u = np.clip((h - collar) / (top - z0 - collar), 0, 1)
    r = s.radius * 0.97 + (flare_top - s.radius * 0.97) * u**1.8
    # The collar: two rings.
    r = r + s.radius * (
        0.1 * np.exp(-(((h - 0.025) / 0.014) ** 2)) + 0.06 * np.exp(-(((h - 0.056) / 0.008) ** 2))
    )
    relief = np.zeros_like(r)
    groove = np.zeros_like(r)
    tip = np.zeros_like(r)
    leaves = 8
    for tier, (lo, hi, offset) in enumerate(((0.0, 0.62, 0.0), (0.25, 1.0, 0.5))):
        v = (u - lo) / (hi - lo)  # up the leaf: 0 at its foot, 1 at its tip
        inside = (v > 0) & (v < 1)
        # Angle from the leaf's midrib, as a fraction of its half-width.
        a = ((tt / (2 * math.pi) * leaves - offset + 0.5) % 1) - 0.5
        width = 0.46 * np.sin(np.pi * np.clip(v, 0, 1) ** 0.8) ** 0.6 + 0.04
        width = width * (1 + 0.12 * np.sin(np.clip(v, 0, 1) * 5 * 2 * np.pi))  # lobed edges
        w = np.clip(1 - (a / np.maximum(width, 1e-3)) ** 2, 0, 1)
        swell = w**0.5 * np.sin(np.pi * np.clip(v, 0, 1)) ** 0.7
        curl = np.clip((v - 0.7) / 0.3, 0, 1) ** 2 * w  # the tip turns out and over
        amount = (0.2 if tier == 0 else 0.26) * s.radius
        lifted = np.where(inside, swell * amount + curl * 1.3 * amount, 0)
        relief = np.maximum(relief, lifted)
        rib = np.exp(-((a / 0.035) ** 2)) * inside * np.clip(v * 2, 0, 1) * (1 - curl)
        groove = np.maximum(groove, rib * (relief == lifted))
        tip = np.maximum(tip, np.where(inside, curl, 0))
    r = r + relief - 0.04 * s.radius * groove
    pts = np.stack([r * np.cos(tt), r * np.sin(tt), zz], axis=-1)
    start = len(b.v)
    b.grid(pts, "capital")
    hollow = np.clip(1 - relief / (0.2 * s.radius), 0, 1) * (u > 0.02)
    b.shade(start, 1.0 - 0.28 * hollow - 0.25 * groove + 0.12 * tip, "capital")
