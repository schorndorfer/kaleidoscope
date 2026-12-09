"""Usage: python -I blender/smooth_seams.py <frames> <out> <seam,seam,...>

Smooth the brightness steps where render chunks join: each chunk is a fresh Godot whose
temporal effects (fog reprojection, TAA history) start unsettled, so its first frames sit a few
percent off the previous chunk's. Per channel, scale the new chunk to continue the old one, the
correction easing out over RAMP frames. Writes a folder of links plus the corrected frames."""

import os
import sys

import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
seams = [int(s) for s in sys.argv[3].split(",")]
RAMP = 60
N = len([f for f in os.listdir(src) if f.endswith(".png")])
os.makedirs(out, exist_ok=True)
name = "frame%06d.png"


def load(i):
    return np.asarray(Image.open(os.path.join(src, name % i)), dtype=np.float32)


for s in seams:
    small = [
        np.asarray(Image.open(os.path.join(src, name % i)).reduce(8), dtype=np.float64)
        .reshape(-1, 3)
        .mean(0)
        for i in (s - 3, s - 2, s - 1, s)
    ]
    expect = small[2] + (small[2] - small[0]) / 2.0  # the old chunk's trend, one frame on
    g = expect / small[3]
    print(s, "gain", np.round(g, 4))
    if np.abs(g - 1).max() < 0.004:
        continue
    for k in range(RAMP):
        i = s + k
        if i >= N:
            break
        w = 1.0 - k / RAMP
        gain = g**w
        img = load(i) * gain
        Image.fromarray(np.clip(np.round(img), 0, 255).astype(np.uint8)).save(
            os.path.join(out, name % i), compress_level=1
        )

for i in range(N):
    p = os.path.join(out, name % i)
    if not os.path.exists(p):
        os.symlink(os.path.join(src, name % i), p)
print("done", N)
