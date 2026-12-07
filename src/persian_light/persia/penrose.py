"""Penrose rhombs (P3) as a base for star patterns (pl-rgs).

Two rhombs, a thick one (72° and 108°) and a thin one (36° and 144°), tile the plane
without ever repeating; this patch, grown from a sun, is fivefold symmetric about its
centre. They are made
here by subdividing Robinson triangles: a "sun" of ten golden triangles round the origin,
each split by the golden ratio again and again (deflation); every triangle is half a rhomb,
the two halves meeting along its base.

On them, Hankin's construction (the irregular tiles' version, ``hankin_segments``, as
girih's straps use) gives quasi-periodic star patterns with tenfold stars; Kaplan (2005)
draws such patterns. Lu and Steinhardt (2007) found girih panels at the Darb-i Imam
shrine in Isfahan whose order is close to a Penrose tiling's; this is the plain tiling, not
that subdivision (pl-1gd).

Coordinates are at unit edge, the sun centred on the origin. The subdivision follows the
usual construction (as in Preshing's write-up of Robinson triangles), ours to check.
"""

from __future__ import annotations

import cmath
import math

import numpy as np
from shapely.geometry import box

from persian_light.persia.girih import GirihRegion, GirihTile, tile_regions

PHI = (1 + math.sqrt(5)) / 2
THICK, THIN = "thick", "thin"
# Palette slots, as girih's (palettes.GIRIH_SLOTS): the ground merging across tiles, then
# the pieces each kind of rhomb encloses.
SLOTS = {"ground": 0, THICK: 1, THIN: 2}

# (kind, apex, base end, base end) as complex numbers. "thin" triangles (36° at the apex)
# are halves of thin rhombs, "thick" ones (108° at the apex) halves of thick ones.
Triangle = tuple[str, complex, complex, complex]


def sun(radius: float) -> list[Triangle]:
    """Ten thin-rhomb halves round the origin, their legs ``radius`` long."""
    out = []
    for i in range(10):
        b = cmath.rect(radius, (2 * i - 1) * math.pi / 10)
        c = cmath.rect(radius, (2 * i + 1) * math.pi / 10)
        if i % 2 == 0:
            b, c = c, b  # alternate, so neighbours mirror each other
        out.append((THIN, 0j, b, c))
    return out


def deflate(triangles: list[Triangle]) -> list[Triangle]:
    """Each triangle split into smaller ones, the edges shrinking by the golden ratio."""
    out: list[Triangle] = []
    for kind, a, b, c in triangles:
        if kind == THIN:
            p = a + (b - a) / PHI
            out += [(THIN, c, p, b), (THICK, p, c, a)]
        else:
            q = b + (a - b) / PHI
            r = b + (c - b) / PHI
            out += [(THICK, r, c, a), (THICK, q, r, b), (THIN, r, q, a)]
    return out


def rhombs(triangles: list[Triangle]) -> list[GirihTile]:
    """Each triangle's rhomb (it and its mirror across its base), once each, its vertices
    counter-clockwise."""
    seen: dict[tuple[int, int], GirihTile] = {}
    for kind, a, b, c in triangles:
        d = b + c - a  # the apex mirrored across the base
        centre = (a + d) / 2
        key = (round(centre.real * 1e6), round(centre.imag * 1e6))
        if key in seen:
            continue
        v = np.array([[p.real, p.imag] for p in (a, b, d, c)])
        x, y = v[:, 0], v[:, 1]
        if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() < 0:
            v = v[::-1]
        seen[key] = GirihTile(kind, v)
    return list(seen.values())


def patch(half_width: float, half_height: float) -> list[GirihTile]:
    """The rhombs of a unit-edge Penrose tiling that meet the rectangle ±half_width by
    ±half_height round the sun's centre. The sun starts big enough to cover it, and
    triangles wholly outside are dropped as it's subdivided."""
    reach = math.hypot(half_width, half_height) + 2.0
    n = math.ceil(math.log(reach) / math.log(PHI))
    tris = sun(PHI**n)  # after n subdivisions, the edges are 1
    region = box(-half_width, -half_height, half_width, half_height)
    for k in range(n):
        tris = deflate(tris)
        size = PHI ** (n - k - 1)  # the triangles' legs now
        keep = region.buffer(2 * size)
        tris = [t for t in tris if _meets(t, keep.bounds)]
    return [r for r in rhombs(tris) if r.polygon.intersects(region)]


def _meets(t: Triangle, bounds: tuple[float, float, float, float]) -> bool:
    xs = [p.real for p in t[1:]]
    ys = [p.imag for p in t[1:]]
    x0, y0, x1, y1 = bounds
    return max(xs) >= x0 and min(xs) <= x1 and max(ys) >= y0 and min(ys) <= y1


def regions(tile: GirihTile, angle: float) -> list[GirihRegion]:
    """A rhomb split by its Hankin straps at ``angle``: the ground along its edges (merging
    across tiles) and the pieces it encloses (girih.tile_regions)."""
    return tile_regions(tile, angle)
