import json, math, sys, numpy as np
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1])); segs = np.array([s[:4] for s in D["segments"]])
cx, cy = (10 + 634) / 2, (7 + 625) / 2
SIDE = 4 + 4 * math.sqrt(2)
sx, sy = 624 / SIDE, 618 / SIDE
def plan(x, y): return np.stack([(x - cx) / sx, -(y - cy) / sy], -1)
P0 = plan(segs[:, 0], segs[:, 1]); P1 = plan(segs[:, 2], segs[:, 3])
# All 8 images of each segment folded into the octant 0 <= y <= x.
def fold(p):
    x, y = np.abs(p[..., 0]), np.abs(p[..., 1])
    return np.stack([np.maximum(x, y), np.minimum(x, y)], -1)
ends = np.vstack([fold(P0), fold(P1)])
# Cluster endpoints in the octant.
clusters = []
for p in ends:
    for c in clusters:
        if np.linalg.norm(c[0] / c[1] - p) < 0.12:
            c[0] += p; c[1] += 1; break
    else:
        clusters.append([p.copy(), 1])
pts = sorted(((c[0] / c[1]).round(3).tolist(), c[1]) for c in clusters)
strong = [(p, n) for p, n in pts if n >= 3]
print(len(strong), "octant vertices seen at least 3 times (x, y in modules; count):")
for p, n in strong: print(" ", p, n)
