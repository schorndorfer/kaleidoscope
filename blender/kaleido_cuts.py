"""Kaleidoscope transitions between a recorded tour's shots (pl-yd9), on its frames.

Around each cut the outgoing shot dissolves into its own kaleidoscope: the picture folded into
mirrored wedges (n of them doubled, as a kaleidoscope's two mirrors make), turning about the
centre and drawing in a little. At the cut, both pictures fully mirrored, the incoming shot's
kaleidoscope takes over (a few frames' crossfade), and unfolds into the shot. The first half
of a transition uses the outgoing shot's last frames, the second half the incoming one's
first, so no extra frames are rendered. Plain numpy, any frame size.

    uv run python -I blender/kaleido_cuts.py --frames <dir> --tour <tour.json> --fps 30 \\
        --out <dir> [--seconds 2.4] [--wedges 6,8]

The tour's shot lengths ("seconds") give the cuts; frames are frame000000.png … as the tour
recorder writes them (godot/README.md, --frames_dir). Writes the same names to --out.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image


def smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


class Kaleidoscope:
    """Folds a frame about its centre: n wedges, each mirrored, turned by `turn`."""

    def __init__(self, w: int, h: int) -> None:
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        self.cx, self.cy = (w - 1) / 2, (h - 1) / 2
        self.r = np.hypot(x - self.cx, y - self.cy)
        self.theta = np.arctan2(y - self.cy, x - self.cx)
        self.w, self.h = w, h

    def aim(self, img: np.ndarray, bins: int = 36) -> float:
        """The direction from the centre where the picture's colour is richest (saturation ×
        brightness, summed by angle): the glass and its light, which the wedges then show."""
        mx, mn = img.max(axis=2), img.min(axis=2)
        rich = (mx - mn) * mx / 255.0
        b = ((self.theta + math.pi) / (2 * math.pi) * bins).astype(int) % bins
        score = np.bincount(
            b.ravel(), weights=(rich * (self.r > 0.15 * self.r.max())).ravel(), minlength=bins
        )
        score = np.convolve(np.r_[score[-2:], score, score[:2]], np.ones(5) / 5, mode="valid")
        return (int(np.argmax(score)) + 0.5) / bins * 2 * math.pi - math.pi

    def fold(
        self, img: np.ndarray, n: int, turn: float, zoom: float, aim: float = -math.pi / 2
    ) -> np.ndarray:
        wedge = math.pi / n
        phi = np.mod(self.theta - turn, 2 * wedge)
        phi = np.where(phi > wedge, 2 * wedge - phi, phi)  # the mirror
        # Each wedge shows the same slice of the picture, the one toward `aim` (the glass).
        src = phi + aim - wedge / 2
        rr = self.r * zoom
        sx = self.cx + rr * np.cos(src)
        sy = self.cy + rr * np.sin(src)
        # Beyond the frame, reflect back in (a kaleidoscope has no edge).
        sx = np.abs(np.mod(sx + self.w, 2 * self.w - 2) - (self.w - 1))
        sx = (self.w - 1) - sx
        sy = np.abs(np.mod(sy + self.h, 2 * self.h - 2) - (self.h - 1))
        sy = (self.h - 1) - sy
        return bilinear(img, sx, sy)


def bilinear(img: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    x0 = np.clip(np.floor(x).astype(np.int32), 0, img.shape[1] - 2)
    y0 = np.clip(np.floor(y).astype(np.int32), 0, img.shape[0] - 2)
    fx = (x - x0)[..., None]
    fy = (y - y0)[..., None]
    a = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    b = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    return a * (1 - fy) + b * fy


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=Path, required=True)
    ap.add_argument("--tour", type=Path, required=True)
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seconds", type=float, default=2.4)  # the whole transition
    ap.add_argument("--wedges", default="6,8")  # alternating cut to cut
    args = ap.parse_args()
    shots = json.loads(args.tour.read_text())["shots"]
    frames = sorted(args.frames.glob("frame*.png"))
    args.out.mkdir(parents=True, exist_ok=True)
    cuts, t = [], 0.0
    for s in shots[:-1]:
        t += float(s["seconds"])
        cuts.append(round(t * args.fps))
    half = round(args.seconds * args.fps / 2)
    blend = max(2, round(0.15 * args.fps))  # frames of crossfade at the cut itself
    wedges = [int(w) for w in args.wedges.split(",")]
    first = np.asarray(Image.open(frames[0]).convert("RGB"), np.float32)
    k = Kaleidoscope(first.shape[1], first.shape[0])

    def load(i: int) -> np.ndarray:
        return np.asarray(
            Image.open(frames[min(max(i, 0), len(frames) - 1)]).convert("RGB"), np.float32
        )

    touched = set()  # frames written as they're made: 864 held at 4K would be ~86 GB
    for ci, cut in enumerate(cuts):
        n = wedges[ci % len(wedges)]
        aim_out = k.aim(load(cut - half))  # each shot folds round its own glass
        aim_in = k.aim(load(cut + half - 1))
        for f in range(cut - half, cut + half):
            if not 0 <= f < len(frames):
                continue
            u = (f - (cut - half)) / (2 * half)  # 0 … 1 across the transition
            depth = smooth(1 - abs(2 * u - 1) * 1.15)  # 0 at the ends, 1 around the cut
            turn = 2.2 * (u - 0.5)  # radians: a steady turn through the transition
            zoom = 1.0 - 0.25 * depth
            own = load(f)  # the shot this frame belongs to (before the cut: outgoing)
            folded = k.fold(own, n, turn, zoom, aim_in if f >= cut else aim_out)
            if abs(f - cut) < blend:  # at the cut: the other shot's kaleidoscope too
                other = load(cut - 1 if f >= cut else cut)
                w = 0.5 + 0.5 * (f - cut + 0.5) / blend  # 0 → 1 across the blend
                other_fold = k.fold(other, n, turn, zoom, aim_out if f >= cut else aim_in)
                folded = (
                    other_fold * (1 - w) + folded * w
                    if f >= cut
                    else folded * (1 - w) + other_fold * w
                )
            out = own * (1 - depth) + folded * depth
            dest = args.out / frames[f].name
            if dest.is_symlink():
                dest.unlink()
            Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(dest, compress_level=1)
            touched.add(f)
        print(f"cut {ci + 1}/{len(cuts)} at frame {cut}", flush=True)
    for i, path in enumerate(frames):
        if i in touched:
            continue
        dest = args.out / path.name
        if dest.exists() or dest.is_symlink():
            dest.unlink()
        dest.symlink_to(path.resolve())
    print(
        f"{len(cuts)} kaleidoscope transitions over {len(touched)} frames; "
        f"{len(frames)} frames in {args.out}"
    )


if __name__ == "__main__":
    main()
