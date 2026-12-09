"""Girih subdivision (pl-1gd): large girih tiles filled with small ones, as at the Darb-i Imam
shrine in Isfahan (1453), where one girih pattern is drawn inside another at a larger scale.

Lu & Steinhardt (Science 315, 2007, Fig. 3D-E) draw the shrine's two rules: a large bowtie and
a large decagon, each filled with small decagons, elongated hexagons and bowties, the small
edge 1/(2φ³) of the large one; the same rules fit the shrine's portal and a portal of the
Friday Mosque of Isfahan (their fig. S7). They give no hexagon rule, so a pattern of large
decagons and bowties subdivides once. The rules (data/girih_subdivision.json) were read
from the figure's vector paths and made exact (prototypes/girih_subdivision): every small edge
exactly 1/(2φ³) along one of the ten girih directions, each rule centred by its symmetry
(the decagon's has all ten turns and mirrors, the bowtie's its four). The small tiles along a
large tile's edge reach past it; the large tile beside it makes the same ones, so they're
merged: across every shared edge the small pattern runs on, its straps unbroken.
"""

from __future__ import annotations

import json
import math
from functools import cache
from importlib import resources

import numpy as np
from shapely.geometry import Polygon, box

from persian_light.persia.girih import GirihTile, grow_patch, tile_template

PHI = (1 + math.sqrt(5)) / 2
RATIO = 2 * PHI**3  # large edge / small edge
LARGE = ("decagon", "bowtie")  # the tiles with rules


@cache
def rules() -> dict[str, list[tuple[str, np.ndarray]]]:
    """Each large kind's small tiles, in the frame of its template (unit edge)."""
    data = json.loads(
        resources.files("persian_light.persia").joinpath("data/girih_subdivision.json").read_text()
    )
    return {
        kind: [(t["kind"], _ccw(np.array(t["vertices"], dtype=float))) for t in tiles]
        for kind, tiles in data["rules"].items()
    }


def _ccw(v: np.ndarray) -> np.ndarray:
    """Counter-clockwise, as the core's tiles run (a fitted tile may have come out mirrored:
    the same shape, its corners the other way round)."""
    x, y = v[:, 0], v[:, 1]
    return v if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() > 0 else v[::-1].copy()


def _frame(tile: GirihTile) -> tuple[np.ndarray, np.ndarray]:
    """The similarity (matrix, offset) taking the kind's template (unit edge) onto the tile."""
    t = tile_template(tile.kind)
    v = tile.vertices
    for j in range(len(v)):
        a, b = v[j], v[(j + 1) % len(v)]
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        s = float(np.linalg.norm(b - a))
        m = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]]) * s
        placed = t @ m.T + a
        if all(np.min(np.linalg.norm(v - p, axis=1)) < 1e-6 * s for p in placed):
            return m, a
    raise ValueError(f"not a {tile.kind}")


def subdivide(tiles: list[GirihTile]) -> list[GirihTile]:
    """The small girih tiles filling large decagons and bowties, each once (those straddling
    two large tiles are made by both and merged)."""
    out: dict[tuple[str, int, int], GirihTile] = {}
    for tile in tiles:
        if tile.kind not in LARGE:
            raise ValueError(f"no subdivision rule for a {tile.kind} (only {', '.join(LARGE)})")
        m, a = _frame(tile)
        scale = float(np.linalg.norm(m[:, 0]))
        for kind, verts in rules()[tile.kind]:
            v = verts @ m.T + a
            c = v.mean(axis=0)
            q = 1e-3 * scale  # merge within a thousandth of the large edge
            key = (kind, round(c[0] / q), round(c[1] / q))
            near = next(
                (
                    k
                    for k in (
                        (kind, key[1] + dx, key[2] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    )
                    if k in out
                ),
                None,
            )
            if near is None:
                out[key] = GirihTile(kind, v)
    return list(out.values())


def darb_i_imam(
    bounds: tuple[float, float, float, float],
) -> tuple[list[GirihTile], list[GirihTile]]:
    """A two-scale pattern covering ``bounds`` (x0, y0, x1, y1) in small edges, as the Darb-i
    Imam's: large decagons and bowties (grown from a large decagon at the origin) and the small
    tiles subdividing them. Returns (large, small), both at small-edge units."""
    x0, y0, x1, y1 = bounds
    big = grow_patch(
        box(x0 / RATIO, y0 / RATIO, x1 / RATIO, y1 / RATIO), order=LARGE, center=(0.0, 0.0)
    )
    big = [GirihTile(t.kind, t.vertices * RATIO) for t in big]
    region = box(*bounds)
    small = [t for t in subdivide(big) if Polygon(t.vertices).intersects(region)]
    return big, small
