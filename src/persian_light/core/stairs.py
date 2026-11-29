"""The mesh of a stair room's flight: treads, risers, the top landing and the soffit above.

The room's own floor is the bottom landing, and its walls (``Room.wall_outline``) reach the
soffit, so this is everything else a renderer needs to draw. Vertices are in plan
coordinates (x, −z, height), like every generated mesh, and in world position: place it at
the origin.
"""

from __future__ import annotations

import numpy as np

from persian_light.core.layout import Room
from persian_light.core.mesh import Mesh, rgba

COLORS = {"tread": "#a08a6c", "riser": "#8c775c", "soffit": "#8a7560"}


def stair_mesh(room: Room) -> Mesh:
    """The flight of ``room`` (a room with a ``Stair``), as one mesh."""
    st = room.stair
    if st is None:
        raise ValueError(f"room {room.id!r} has no stair")
    (fx, fz), (dx, dz), length = room.stair_frame()
    plane = room.wall_plane(st.foot)
    half = room.wall_length(st.foot) / 2
    ux, uz = plane.u[0], plane.u[2]
    going = (length - 2 * st.landing) / (st.risers - 1)  # tread depth
    step = st.rise / st.risers

    verts: list[list[float]] = []
    faces: list[list[int]] = []
    colors: list[str] = []
    parts: list[str] = []

    def world(s: float, across: float, y: float) -> np.ndarray:
        return np.array([fx + s * dx + across * ux, room.level + y, fz + s * dz + across * uz])

    def quad(corners: list[np.ndarray], normal: tuple[float, float, float], part: str) -> None:
        base = len(verts)
        for p in corners:
            verts.append([p[0], -p[2], p[1]])  # world (x, y, z) → plan (x, −z, y)
            colors.append(COLORS[part])
        want = np.array([normal[0], -normal[2], normal[1]])
        for tri in ((0, 1, 2), (0, 2, 3)):
            a, b, c = (np.array(verts[base + k]) for k in tri)
            if np.cross(b - a, c - a) @ want < 0:
                tri = (tri[0], tri[2], tri[1])
            faces.append([base + k for k in tri])
            parts.append(part)

    up, down = (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)
    toward_foot = (-dx, 0.0, -dz)
    for i in range(st.risers):
        s = st.landing + i * going
        y0, y1 = i * step, (i + 1) * step
        quad([world(s, -half, y0), world(s, half, y0), world(s, half, y1), world(s, -half, y1)],
             toward_foot, "riser")  # fmt: skip
        s1 = length if i == st.risers - 1 else s + going  # the last tread is the top landing
        quad([world(s, -half, y1), world(s, half, y1), world(s1, half, y1), world(s1, -half, y1)],
             up, "tread")  # fmt: skip

    # The soffit: flat over the landings, sloping with the walking line between.
    stations = [0.0, st.landing, length - st.landing, length]
    for s0, s1 in zip(stations[:-1], stations[1:], strict=False):
        y0 = room.stair_rise(s0) + st.headroom
        y1 = room.stair_rise(s1) + st.headroom
        quad([world(s0, -half, y0), world(s0, half, y0), world(s1, half, y1), world(s1, -half, y1)],
             down, "soffit")  # fmt: skip

    return Mesh(
        np.array(verts, dtype=float),
        np.array(faces, dtype=np.int64),
        np.array([rgba(c) for c in colors], dtype=np.uint8),
        parts,
    )
