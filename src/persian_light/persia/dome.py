"""The dome chamber's upper works as one mesh: pendentives, the drum and the dome.

The geometry is ``core.dome``'s; this module meshes it in the Persian manner. Rose-tiled
pendentives carry a pale plastered drum pierced by sixteen pointed windows, and the dome
is tiled with the vaults' star pattern in sixteen gores, one over each window, so the
pattern narrows toward the crown as dome tilework does.

Like the vaults, vertices are in plan coordinates (x, −z, height) so the glTF exporter's
plan-to-y-up rotation puts them at world (x, height, z). Faces look inward, toward the
room.
"""

from __future__ import annotations

import math

import numpy as np
import shapely
from shapely.geometry import Polygon, box

from persian_light.core.dome import Dome
from persian_light.core.mesh import Mesh, rgba
from persian_light.persia.tiles import TileDesign
from persian_light.persia.windows import ArchWindow

COLORS = {
    "pendentive": "#c98a7e",  # rose tile
    "drum": "#e9dcc6",  # lime plaster
    "dome": "#e4c9be",  # rose-and-ivory tile, the textured part's average
}
GORES = 16  # the dome's tile pattern repeats this many times round, once per window


def drum_windows(
    half: float, count: int = 16, width: float = 1.0, sill: float = 0.35, spring: float = 1.25
) -> tuple[ArchWindow, ...]:
    """``count`` pointed windows round a drum of radius ``half``, centred in equal bays,
    in the drum's unrolled coordinates."""
    bay = 2 * math.pi * half / count
    return tuple(ArchWindow((k + 0.5) * bay, sill, width, spring) for k in range(count))


def dome_tiles(dome: Dome) -> TileDesign:
    """The dome's tiles: one repeat per gore at the drum, so the pattern wraps exactly."""
    return TileDesign("4.8.8", 62, "qajar-rose", period=dome.circumference / GORES, px_per_m=256)


def build_dome(dome: Dome, n: int = 64) -> Mesh:
    """Pendentives, drum (with its window holes) and dome, as one mesh with UVs on the
    dome (for ``dome_tiles``). ``n`` is the number of segments round the dome."""
    verts: list[np.ndarray] = []
    uvs: list[tuple[float, float]] = []
    faces: list[list[int]] = []
    colors: list[str] = []
    parts: list[str] = []
    cx, cz = dome.center
    axis = np.array([cx, 0.0, cz])

    def add(points: list[np.ndarray], tris: list[tuple[int, int, int]], part: str, uv=None) -> None:
        base = len(verts)
        verts.extend(points)
        uvs.extend(uv if uv is not None else [(0.0, 0.0)] * len(points))
        colors.extend([COLORS[part]] * len(points))
        for tri in tris:
            a, b, c = (points[i] for i in tri)
            # Face inward: toward the room's vertical axis, at the triangle's height.
            mid = (a + b + c) / 3
            inward = np.array([axis[0], mid[1], axis[2]]) - mid
            if part == "dome" or np.linalg.norm(inward) < 1e-9:
                inward = np.array([axis[0], dome.drum_top, axis[2]]) - mid
            if np.dot(np.cross(b - a, c - a), inward) < 0:
                tri = (tri[0], tri[2], tri[1])
            faces.append([base + i for i in tri])
            parts.append(part)

    def grid(points: np.ndarray, part: str, uv: np.ndarray | None = None) -> None:
        rows, cols, _ = points.shape
        tris = []
        for i in range(rows - 1):
            for j in range(cols - 1):
                a = i * cols + j
                tris += [(a, a + 1, a + cols + 1), (a, a + cols + 1, a + cols)]
        add(
            list(points.reshape(-1, 3)),
            tris,
            part,
            None if uv is None else list(map(tuple, uv.reshape(-1, 2))),
        )

    # Pendentives: between the circle (radius a, at the drum's foot) and the square walls.
    a = dome.half
    angles = np.linspace(0, 2 * math.pi, 4 * n + 1)
    radial = np.linspace(0.0, 1.0, 9)
    pts = np.zeros((len(radial), len(angles), 3))
    for j, t in enumerate(angles):
        edge = a / max(abs(math.cos(t)), abs(math.sin(t)))  # the square's boundary
        for i, s in enumerate(radial):
            r = a + s * (edge - a)
            x, z = cx + r * math.cos(t), cz + r * math.sin(t)
            pts[i, j] = (x, dome.pendentive_height(x, z), z)
    grid(pts, "pendentive")

    # Drum: unrolled, each window's bay cut into narrow strips (so no triangle spans much
    # of the curve), the window cut out of each strip, then wrapped round the cylinder.
    h = dome.drum_height
    holes = [Polygon(w.outline()) for w in dome.windows]
    # As many strips as the pendentives' ring and the dome's have segments, so all three meet
    # vertex to vertex: coarser chords lay inside the finer ring, and the slivers between
    # showed the sky as a dotted circle round the drum's foot.
    strip = dome.circumference / (n * 4)
    for k in range(n * 4):
        cell = box(k * strip, 0.0, (k + 1) * strip, h)
        for hole in holes:
            cell = cell.difference(hole)
        if cell.is_empty:
            continue
        tris = shapely.constrained_delaunay_triangles(cell)
        for tri in tris.geoms:
            ring = list(tri.exterior.coords)[:3]
            points = [
                np.array([cx + a * math.cos(s / a), dome.drum_foot + y, cz + a * math.sin(s / a)])
                for s, y in ring
            ]
            add(points, [(0, 1, 2)], "drum")

    # Dome: a grid in angle and height, UVs in gores round and arc length up.
    period = dome_tiles(dome).period
    ts = np.linspace(0.0, dome.top_t, 25)  # up to the crown, or to the oculus's rim
    ang = np.linspace(0, 2 * math.pi, 4 * n + 1)  # the drum's segments (see above)
    pts = np.array([[dome.dome_point(t_a, t) for t_a in ang] for t in ts])
    arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts[:, 0], axis=0), axis=1))])
    uv = np.stack(
        np.broadcast_arrays((ang / (2 * math.pi) * GORES)[None, :], (arc / period)[:, None]),
        axis=-1,
    )
    grid(pts, "dome", uv)

    world = np.array(verts)
    plan = np.column_stack([world[:, 0], -world[:, 2], world[:, 1]])
    return Mesh(
        plan,
        np.array(faces, dtype=np.int64),
        np.array([rgba(c) for c in colors], dtype=np.uint8),
        parts,
        np.array(uvs, dtype=float),
    )
