"""Where the sun is, and whether it reaches a point through an opening.

The same low-precision sun as the viewer's (``web/src/sun.ts``) and the same exact test
its shaders run per pixel (``web/src/glassLight.ts``): follow the ray from the point toward
the sun to the opening's wall plane, check it lands inside the opening, and check no column
stands in the way and, beyond the opening, no building (``Layout.massing``: a court's walls,
a dome chamber across it). Puzzles use this to prove they can be solved.

World axes: metres, y up, north = +z, east = +x: the plan as authored. The renderers' frame
has z south (``core.frame``, pl-5xc); their own copies of ``sun_direction`` negate z.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

import numpy as np
from shapely.geometry import Point, Polygon

from persian_light.core.layout import Column, Solid, Vec3, WallPlane


def sun_direction(solar_hour: float, day_of_year: int, latitude: float) -> Vec3:
    """Unit vector toward the sun at local solar time ``solar_hour`` (12 = on the
    meridian: due south, north of the tropics)."""
    deg = math.pi / 180
    decl = -23.44 * deg * math.cos(2 * math.pi / 365 * (day_of_year + 10))
    hour_angle = 15 * deg * (solar_hour - 12)
    lat = latitude * deg
    sin_elev = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(
        hour_angle
    )
    elev = math.asin(sin_elev)
    az = math.pi + math.atan2(
        math.sin(hour_angle),
        math.cos(hour_angle) * math.sin(lat) - math.tan(decl) * math.cos(lat),
    )
    return (math.cos(elev) * math.sin(az), sin_elev, math.cos(elev) * math.cos(az))


def lit_through(
    point: Vec3,
    sun: Vec3,
    plane: WallPlane,
    outline: Sequence[tuple[float, float]],
    columns: Iterable[Column] = (),
    solids: Iterable[Solid] = (),
) -> bool:
    """Does sunlight reach ``point`` through the opening ``outline`` (wall coordinates on
    ``plane``) without passing through any of ``columns``, or, once outside, any of
    ``solids``?"""
    p, s = np.asarray(point, float), np.asarray(sun, float)
    o, n = np.asarray(plane.origin, float), np.asarray(plane.normal, float)
    facing = s @ n
    if facing >= -0.02 or (p - o) @ n < -0.01:  # sun behind the wall, or point outside
        return False
    t_wall = ((o - p) @ n) / facing
    hit = p + t_wall * s
    if not Polygon(outline).covers(Point(plane.to_wall(tuple(hit)))):
        return False
    if any(_blocks(p, s, t_wall, c) for c in columns):
        return False
    return not any(solid_blocks(p, s, t_wall, b) for b in solids)


def solid_blocks(p: np.ndarray, s: np.ndarray, t_wall: float, b: Solid) -> bool:
    """Is the ray from ``p`` along ``s`` still inside box ``b`` after it has left the room
    through the opening at distance ``t_wall``? (The room's own box, and a court wall that is
    the room's own window wall, lie behind the opening and don't count.) The slab test."""
    lo = np.array([b.x0, b.y0, b.z0]) - p
    hi = np.array([b.x1, b.y1, b.z1]) - p
    d = np.where(np.abs(s) < 1e-9, 1e-9, s)
    t1, t2 = lo / d, hi / d
    enter = np.max(np.minimum(t1, t2))
    leave = np.min(np.maximum(t1, t2))
    return bool(leave > max(enter, t_wall + 0.01))


def _blocks(p: np.ndarray, s: np.ndarray, t_max: float, c: Column) -> bool:
    """The viewer's ``columnClear``: the ray inside the column's circle, between the point and
    the wall, within the column's height."""
    dx, dz = p[0] - c.center[0], p[2] - c.center[1]
    a = max(s[0] ** 2 + s[2] ** 2, 1e-6)
    half_b = dx * s[0] + dz * s[2]
    disc = half_b**2 - a * (dx * dx + dz * dz - c.radius**2)
    if disc <= 0:
        return False
    root = math.sqrt(disc)
    t1, t2 = (-half_b - root) / a, (-half_b + root) / a
    enter, leave = max(t1, 0.0), min(t2, t_max)
    if t2 <= 1e-3 or enter >= leave:
        return False
    y0, y1 = p[1] + s[1] * enter, p[1] + s[1] * leave
    return min(y0, y1) < c.base + c.height and max(y0, y1) > c.base
