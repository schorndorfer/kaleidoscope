"""Read Ulrich Harb's plan for the south octagon vault at Takht-i Sulayman (1978; the plan the
Heidelberg muqarnas project builds on, vngg.iwr.uni-heidelberg.de/Muqarnas) into straight
segments, from its raster image, for pl-psu.17.

The drawing's thick lines outline the cells (al-Kāshī's elements in plan: squares, rhombi,
almonds, jugs, bipeds and halves); thin lines divide cells into facets; grey and white shade
alternate tiers. Every outline runs along a multiple of 22.5°, so lines are found by a Hough
transform restricted to those 16 directions on the thick ink (thin lines eroded away), and each
line's inked stretches become segments, in the image's pixels. `exact.py` makes them exact.

    uv run python -I prototypes/muqarnas_harb/extract.py <plan.jpg> <segments.json> [<debug.png>]
"""

from __future__ import annotations

import json
import math
import sys

import numpy as np
from PIL import Image, ImageDraw

LINE = 50  # darker than this is ink (the shading's hatch is lighter)
DIRECTIONS = 8  # line directions 0°, 22.5°, … 157.5°
MIN_RUN = 14  # px: shorter inked stretches are noise or thin lines' remains
GAP = 4  # px: a break this short in a stretch is bridged


def neighbours(m: np.ndarray, four: bool) -> list[np.ndarray]:
    p = np.pad(m, 1)
    h, w = m.shape
    off = [(-1, 0), (0, 1), (1, 0), (0, -1)] if four else [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    return [p[1 + dy : h + 1 + dy, 1 + dx : w + 1 + dx] for dy, dx in off]


def thick_ink(a: np.ndarray) -> np.ndarray:
    ink = a < LINE
    core = ink.copy()
    for s in neighbours(ink, four=True):
        core &= s  # thin (1-2 px) lines vanish, thick (3-4 px) keep a core
    grown = core.copy()
    for s in neighbours(core, four=False):
        grown |= s
    return grown & ink


def segments(mask: np.ndarray) -> list[tuple[float, float, float, float, int]]:
    """Straight inked stretches along the 16 directions: (x0, y0, x1, y1, direction index)."""
    ys, xs = np.nonzero(mask)
    out = []
    for k in range(DIRECTIONS):
        th = k * math.pi / DIRECTIONS
        d = np.array([math.cos(th), math.sin(th)])  # along the line (image coords, y down)
        n = np.array([-d[1], d[0]])  # across it
        rho = xs * n[0] + ys * n[1]
        t = xs * d[0] + ys * d[1]
        lo = math.floor(rho.min())
        hist = np.bincount((rho - lo).round().astype(int))
        # Peaks: lines with plenty of ink, local maxima over ±2 px.
        for r in np.flatnonzero(hist > MIN_RUN):
            win = hist[max(0, r - 2) : r + 3]
            if hist[r] < win.max() or (hist[r] == win.max() and np.argmax(win) != min(r, 2)):
                continue
            sel = np.abs(rho - (r + lo)) <= 1.5
            # The line's position: the mean across the stroke, for precision.
            rr = float(rho[sel].mean())
            tt = np.sort(t[sel])
            # Runs of ink along it, short gaps bridged.
            starts = [tt[0]]
            ends = []
            for a_, b_ in zip(tt[:-1], tt[1:], strict=True):
                if b_ - a_ > GAP:
                    ends.append(a_)
                    starts.append(b_)
            ends.append(tt[-1])
            for s0, s1 in zip(starts, ends, strict=True):
                if s1 - s0 >= MIN_RUN:
                    p0 = rr * n + s0 * d
                    p1 = rr * n + s1 * d
                    out.append((float(p0[0]), float(p0[1]), float(p1[0]), float(p1[1]), k))
    return out


def main() -> None:
    img = Image.open(sys.argv[1]).convert("L")
    a = np.asarray(img, float)
    segs = segments(thick_ink(a))
    json.dump({"size": img.size, "segments": segs}, open(sys.argv[2], "w"))
    print(len(segs), "segments; by direction:", np.bincount([s[4] for s in segs], minlength=DIRECTIONS).tolist())
    if len(sys.argv) > 3:
        dbg = img.convert("RGB").point(lambda v: 160 + v // 3)
        d = ImageDraw.Draw(dbg)
        for x0, y0, x1, y1, _ in segs:
            d.line([(x0, y0), (x1, y1)], fill=(200, 0, 0), width=2)
        dbg.save(sys.argv[3])


if __name__ == "__main__":
    main()
