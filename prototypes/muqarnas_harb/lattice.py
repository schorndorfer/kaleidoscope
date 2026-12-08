"""Read Harb's Takht-i Sulayman plan onto the exact 45° grid (pl-psu.17).

The plan is (4 + 4√2) modules square (its frame measures so, and the folded measurements
land on the grid's values). Its cell outlines run between points whose coordinates are sums of
whole modules and √½ (a + b√½), along multiples of 45°, apart from the almonds' short sides.
So instead of measuring vertices, test the grid itself: between each grid point and its
nearest grid neighbour in each of the 8 directions, is the drawing's thick ink there? The
inked steps are the plan's edges, exact by construction. Ink no step explains is reported, to
find the 22.5° edges (almonds) separately.

    uv run python -I prototypes/muqarnas_harb/lattice.py <plan.jpg> <edges.json> [<overlay.png>]
"""

from __future__ import annotations

import json
import math
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from extract import thick_ink  # noqa: E402

R2 = math.sqrt(0.5)
HALF = 2 + 2 * math.sqrt(2)  # half the plan's side, modules
FRAME = (10, 7, 634, 625)  # the drawn frame in the image, px
COVER = 0.85  # share of a step's samples that must lie on thick ink


def frame_map():
    x0, y0, x1, y1 = FRAME
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    sx, sy = (x1 - x0) / (2 * HALF), (y1 - y0) / (2 * HALF)
    return lambda x, y: (cx + x * sx, cy - y * sy)


def grid_values() -> list[tuple[int, int, float]]:
    """Coordinates a + b√½ within the plan: (a, b, value)."""
    out = []
    for a in range(-6, 7):
        for b in range(-8, 9):
            v = a + b * R2
            if -HALF - 1e-9 <= v <= HALF + 1e-9:
                out.append((a, b, v))
    return out


def main() -> None:
    img = Image.open(sys.argv[1]).convert("L")
    mask = thick_ink(np.asarray(img, float))
    # Thicken a little: the test asks whether ink lies within ~1.5 px of the line.
    m = mask.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            m |= np.roll(np.roll(mask, dy, 0), dx, 1)
    to_px = frame_map()
    vals = sorted({round(v, 9) for _, _, v in grid_values()})
    vals_arr = np.array(vals)

    def inked(p: np.ndarray, q: np.ndarray) -> float:
        n = max(4, int(np.hypot(*(np.array(to_px(*q)) - np.array(to_px(*p)))) / 1.5))
        hits = 0
        for t in np.linspace(0.08, 0.92, n):  # keep off the ends (junctions blur)
            x, y = to_px(*(p + t * (q - p)))
            xi, yi = int(round(x)), int(round(y))
            hits += bool(0 <= yi < m.shape[0] and 0 <= xi < m.shape[1] and m[yi, xi])
        return hits / n

    # Grid points in the octant 0 <= y <= x (the rest follow by symmetry), a little beyond.
    pts = [np.array([x, y]) for x in vals for y in vals if -1e-9 <= y <= x + 1e-9 and x >= 0]
    steps = []
    dirs = [np.array(d, float) for d in ((1, 0), (R2, R2), (0, 1), (-R2, R2))]
    for p in pts:
        for d in dirs:
            # The nearest grid point along d: for axis directions, the next value; for diagonals,
            # the nearest t with both coordinates on the grid.
            best = None
            for t in sorted({abs(v - p[0]) / abs(d[0]) if d[0] else abs(v - p[1]) / abs(d[1]) for v in vals}):
                if t < 1e-6 or t > 1.6:
                    continue
                q = p + t * d
                if np.min(np.abs(vals_arr - q[0])) < 1e-7 and np.min(np.abs(vals_arr - q[1])) < 1e-7:
                    best = q
                    break
            if best is None:
                continue
            if best[1] > best[0] + 1e-9 + 0.0 and p[1] > p[0] - 1e-9 and False:
                continue
            c = inked(p, best)
            if c >= COVER:
                steps.append((p.tolist(), best.tolist(), round(c, 2)))
    json.dump({"steps": steps}, open(sys.argv[2], "w"))
    print(len(steps), "inked grid steps in the octant")
    if len(sys.argv) > 3:
        dbg = Image.open(sys.argv[1]).convert("RGB").point(lambda v: 150 + v // 3)
        d = ImageDraw.Draw(dbg)
        for p, q, _ in steps:
            d.line([to_px(*p), to_px(*q)], fill=(220, 0, 0), width=2)
        dbg.save(sys.argv[3])


if __name__ == "__main__":
    main()
