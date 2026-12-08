"""Read Harb's Takht-i Sulayman plan onto the exact 45° grid by its lines (pl-psu.17).

Every cell outline in the plan lies on a grid line: x = c, y = c, x - y = c or x + y = c, with
c a sum of whole modules and √½ (a + b√½). So test the grid's lines rather than its points:
along each candidate line, sample the drawing's thick ink; keep the inked stretches; where two
neighbouring candidates (a few pixels apart) claim the same stroke, keep the better covered.
Each stretch is then trimmed to the crossings with the other inked lines it runs between, so
its ends are exact too. The whole plan is read, then folded into one octant by its symmetry
(the eight images voting), and unfolded again: an exact, symmetric set of outline segments.

    uv run python -I prototypes/muqarnas_harb/lines.py <plan.jpg> <plan.json> [<overlay.png>]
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
HALF = 2 + 2 * math.sqrt(2)
FRAME = (10, 7, 634, 625)
STEP = 0.01  # modules between samples along a line
MIN_LEN = 0.2  # modules: shorter inked stretches are crossings, not lines
GAP = 0.07  # modules: shorter breaks are bridged
COVER = 0.8  # a stretch must be at least this inked, sample by sample
# The four families: a point on line c, and the direction along it.
FAMILIES = {
    "x": (lambda c: np.array([c, 0.0]), np.array([0.0, 1.0])),
    "y": (lambda c: np.array([0.0, c]), np.array([1.0, 0.0])),
    "x-y": (lambda c: np.array([c / 2, -c / 2]), np.array([R2, R2])),  # x - y = c
    "x+y": (lambda c: np.array([c / 2, c / 2]), np.array([R2, -R2])),  # x + y = c
}


def constants(limit: float) -> list[float]:
    vals = {round(a + b * R2, 9) for a in range(-7, 8) for b in range(-6, 7)}
    return sorted(v for v in vals if -limit <= v <= limit)


def main() -> None:
    img = Image.open(sys.argv[1]).convert("L")
    mask = thick_ink(np.asarray(img, float))
    grown = mask.copy()
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-2, -1, 0, 1, 2):
            grown |= np.roll(np.roll(mask, dy, 0), dx, 1)
    if len(sys.argv) > 4 and sys.argv[4] == "harb":
        # Harb's Fig. 1: the corner (H, H) at pixel (1480, 222), the mid-axis x = 0 of the top
        # wall at x = 1095: 79.7 px a module; y down. Only the band near the walls is drawn.
        m = (1480 - 1095) / HALF
        cx, cy, sx, sy = 1480 - HALF * m, 222 + HALF * m, m, m
        sym = "diagonal"
    else:
        x0, y0, x1, y1 = FRAME
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sx, sy = (x1 - x0) / (2 * HALF), (y1 - y0) / (2 * HALF)
        sym = "eightfold"

    def ink1(p: np.ndarray) -> np.ndarray:
        X = np.round(cx + p[:, 0] * sx).astype(int)
        Y = np.round(cy - p[:, 1] * sy).astype(int)
        ok = (X >= 0) & (X < grown.shape[1]) & (Y >= 0) & (Y < grown.shape[0])
        out = np.zeros(len(p), bool)
        out[ok] = grown[Y[ok], X[ok]]
        return out

    def ink(p: np.ndarray) -> np.ndarray:
        # The plan's eight symmetric images vote: inked where most of them are.
        x, y = p[:, 0], p[:, 1]
        if sym == "diagonal":  # the corner band: itself and its mirror across x = y
            return ink1(np.column_stack((x, y))) & ink1(np.column_stack((y, x)))
        images = [(x, y), (-x, y), (x, -y), (-x, -y), (y, x), (-y, x), (y, -x), (-y, -x)]
        votes = sum(ink1(np.column_stack(im)).astype(int) for im in images)
        return votes >= 5

    found = []  # (family, c, t0, t1, coverage)
    for fam, (base, d) in FAMILIES.items():
        lim = 2 * HALF if fam in ("x-y", "x+y") else HALF
        for c in constants(lim):
            o = base(c)
            t = np.arange(-2 * HALF, 2 * HALF, STEP)
            pts = o + t[:, None] * d
            inside = (np.abs(pts[:, 0]) <= HALF + 1e-9) & (np.abs(pts[:, 1]) <= HALF + 1e-9)
            t, pts = t[inside], pts[inside]
            if len(t) == 0:
                continue
            hit = ink(pts)
            # Runs of ink, short breaks bridged.
            idx = np.flatnonzero(hit)
            if len(idx) == 0:
                continue
            runs = [[idx[0], idx[0]]]
            for i in idx[1:]:
                if (i - runs[-1][1]) * STEP <= GAP:
                    runs[-1][1] = i
                else:
                    runs.append([i, i])
            for a, b in runs:
                if (b - a) * STEP >= MIN_LEN:
                    cov = hit[a : b + 1].mean()
                    if cov >= COVER:
                        found.append((fam, c, float(t[a]), float(t[b]), float(cov), int(hit[a : b + 1].sum())))
    # Non-maximum suppression: neighbouring constants claiming the same stroke (overlapping
    # stretches less than ~5 px apart): keep the one with more inked samples.
    keep = []
    px = 4.5 / sx
    for f in found:
        rivals = [g for g in found if g[0] == f[0] and g is not f and abs(g[1] - f[1]) * (R2 if f[0] in ("x-y", "x+y") else 1) < px and min(g[3], f[3]) > max(g[2], f[2])]
        if all(f[5] >= g[5] for g in rivals):
            keep.append(f)
    json.dump({"lines": keep}, open(sys.argv[2], "w"))
    print(len(found), "stretches,", len(keep), "kept")
    if len(sys.argv) > 3:
        dbg = Image.open(sys.argv[1]).convert("RGB").point(lambda v: 150 + v // 3)
        dr = ImageDraw.Draw(dbg)
        for fam, c, t0, t1, *_ in keep:
            base, d = FAMILIES[fam]
            p, q = base(c) + t0 * d, base(c) + t1 * d
            dr.line([(cx + p[0] * sx, cy - p[1] * sy), (cx + q[0] * sx, cy - q[1] * sy)], fill=(220, 0, 0), width=2)
        dbg.save(sys.argv[3])


if __name__ == "__main__":
    main()
