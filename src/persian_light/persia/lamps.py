"""Hanging oil lamps for the Glass Hall (pl-7n6), the dome chamber and the vestibule (pl-g4d) at
night: a glass bowl of oil in a brass ring, on three short chains that gather into one long one
from the crown of a vault, from the dome or from the ceiling.

Oil and candles lit Iran before kerosene became common in the 1890s, and shrines had hanging
lamps. We found no source for how these rooms were lit: the lamps' shape, number and height are
estimates (docs/expert-review.md).
"""

from __future__ import annotations

import math

import numpy as np

from persian_light.core.bays import BayGrid
from persian_light.core.dome import Dome
from persian_light.core.layout import Lamp
from persian_light.core.mesh import Mesh, rgba
from persian_light.core.shapes import limb

ASSET = "hanging-lamp"
# The same lamp on other lengths of chain (renderers know them by how their names start).
DOME_ASSET = "hanging-lamp-dome"
VESTIBULE_ASSET = "hanging-lamp-vestibule"
HAMMAM_COLD_ASSET = "hanging-lamp-sarbineh"  # the baths' cold hall, from its dome
HAMMAM_HOT_ASSET = "hanging-lamp-hammam"  # the hot hall, from its arches
APART = 2.2  # the dome chamber's pair: each this far from the middle, m
FLAME_HEIGHT = 2.75  # m above the floor
VESTIBULE_FLAME = 3.0  # higher, clear of the first view: out through the door to the court
BOTTOM = -0.24  # the bowl's foot, below the flame
RIM = 0.05  # the bowl's lip, above the flame
GATHER = 0.5  # where the three chains meet, above the flame
COLORS = {"glass": "#f3d9a4", "brass": "#6b4a1f"}

# The bowl from its foot up: (radius, height from the flame). Narrow below, swelling, drawn in
# at the neck and flared at the lip.
BOWL = (
    (0.0, BOTTOM), (0.035, BOTTOM), (0.03, -0.215), (0.07, -0.19), (0.115, -0.14),
    (0.13, -0.09), (0.12, -0.04), (0.105, -0.01), (0.11, 0.02), (0.135, RIM),
)  # fmt: skip
RING = ((0.137, 0.03), (0.15, 0.035), (0.15, 0.055), (0.137, 0.06))


def aisle_lamps(grid: BayGrid, room: str) -> tuple[Lamp, ...]:
    """One over the middle of every bay of the middle aisle."""
    i = (len(grid.xs) - 2) // 2
    x = (grid.xs[i] + grid.xs[i + 1]) / 2
    return tuple(
        Lamp((x, FLAME_HEIGHT, (z0 + z1) / 2), room)
        for z0, z1 in zip(grid.zs[:-1], grid.zs[1:], strict=True)
    )


def dome_lamps(dome: Dome, room: str) -> tuple[Lamp, ...]:
    """A pair, side by side as you come in from the court."""
    cx, cz = dome.center
    return tuple(Lamp((cx + s * APART, FLAME_HEIGHT, cz), room) for s in (-1, 1))


def dome_chain(dome: Dome, apart: float = APART) -> float:
    """From a flame of ``dome_lamps`` (or one ``apart`` from the middle) up to the dome above."""
    t = math.acos(apart / dome.half) / (math.pi / 2)
    return float(dome.dome_point(0.0, t)[1]) - FLAME_HEIGHT


def _lathe(profile, segments: int = 32) -> tuple[np.ndarray, np.ndarray]:
    """(radius, height) points, going up, swept round the axis; faces point outward."""
    a = np.linspace(0, 2 * math.pi, segments, endpoint=False)
    v = np.array([[(r * math.cos(t), r * math.sin(t), z) for t in a] for r, z in profile])
    f = []
    for i in range(len(profile) - 1):
        for j in range(segments):
            p, q = i * segments + j, i * segments + (j + 1) % segments
            f += [(p, q, q + segments), (p, q + segments, p + segments)]
    return v.reshape(-1, 3), np.array(f)


def lamp_mesh(chain: float) -> Mesh:
    """A lamp with its flame at the origin (plan coordinates, z up), its chain reaching
    ``chain`` metres above."""
    pieces = [("glass", *_lathe(BOWL)), ("brass", *_lathe(RING))]
    top = np.array([0.0, 0.0, GATHER])
    for k in range(3):
        t = 2 * math.pi * k / 3
        hook = np.array([0.145 * math.cos(t), 0.145 * math.sin(t), RIM])
        pieces.append(("brass", *limb(hook, top, 0.004, 0.004)))
    pieces.append(("brass", *limb(top, np.array([0.0, 0.0, chain]), 0.007, 0.007)))
    verts, faces, colors, parts = [], [], [], []
    n = 0
    for part, v, f in pieces:
        verts.append(v)
        faces.append(np.asarray(f) + n)
        colors += [rgba(COLORS[part])] * len(v)
        parts += [part] * len(f)
        n += len(v)
    return Mesh(
        np.concatenate(verts),
        np.concatenate(faces).astype(np.int64),
        np.array(colors, dtype=np.uint8),
        parts,
    )
