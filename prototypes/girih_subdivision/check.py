import json, math, sys, numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from persian_light.persia.girih import grow_patch, tile_template, GirihTile
rules = json.load(open(sys.argv[1]))["rules"]

def frame_of(tile):
    """Similarity from the template (unit edge, first edge (0,0)->(1,0)) to this tile."""
    t = tile_template(tile.kind); v = tile.vertices
    # find which vertex rotation matches (tiles are templates turned and moved)
    for j in range(len(v)):
        a, b = v[j], v[(j + 1) % len(v)]
        ang = math.atan2(*(b - a)[::-1]); s = np.linalg.norm(b - a)
        rot = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
        placed = t @ rot.T * s + a
        if np.allclose(np.sort(placed, axis=0), np.sort(v, axis=0), atol=1e-6) and all(min(np.linalg.norm(v - p, axis=1)) < 1e-6 for p in placed):
            return rot * s, a
    raise ValueError("no frame")

def subdivide(tiles):
    out = {}
    for tile in tiles:
        m, a = frame_of(tile)
        for st in rules[tile.kind]:
            v = np.array(st["vertices"]) @ m.T + a
            c = v.mean(axis=0)
            key = (st["kind"], round(c[0] * 1e3), round(c[1] * 1e3))
            hit = next((k2 for k2 in ((st["kind"], key[1] + dx, key[2] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)) if k2 in out), key)
            out.setdefault(hit, []).append(v)
    return out

order = ("decagon", "bowtie")
for half in (2.0, 3.5):
    try:
        big = grow_patch(box(-half, -half, half, half), order=order, center=(0, 0))
    except Exception as e:
        print("grow failed", half, e); continue
    kinds = {t.kind for t in big}
    subs = subdivide(big)
    small = [(k[0], vs[0]) for k, vs in subs.items()]
    # Straddling tiles: the same tile made by two large tiles must agree vertex for vertex.
    shared = [vs for vs in subs.values() if len(vs) > 1]
    disagree = max((max(min(np.linalg.norm(vs[0] - p, axis=1)) for p in vs[i]) for vs in shared for i in range(1, len(vs))), default=0)
    polys = [Polygon(v) for _, v in small]
    over = 0.0
    from shapely.strtree import STRtree
    tree = STRtree(polys)
    for i, p in enumerate(polys):
        for j in tree.query(p):
            if j > i: over += p.intersection(polys[j]).area
    region = unary_union([t.polygon for t in big])
    cover = unary_union(polys).intersection(region).area / region.area
    e = 1 / (2 * ((1 + 5 ** .5) / 2) ** 3)
    print(f"patch ±{half}: {len(big)} large ({sorted(kinds)}) -> {len(small)} small; {len(shared)} made by two large tiles, they agree to {disagree:.1e}; overlap {over / e**2:.1e} e²; cover {cover:.6f}")

# Draw: large tiles' outlines, small tiles filled, overlaps in black.
from PIL import Image, ImageDraw
big = grow_patch(box(-2, -2, 2, 2), order=order, center=(0, 0))
subs = subdivide(big)
small = [(k[0], vs[0]) for k, vs in subs.items()]
W = 1000; k = W / 7.0
img = Image.new("RGB", (W, W), "white"); d = ImageDraw.Draw(img, "RGBA")
px = lambda v: [(W / 2 + x * k, W / 2 - y * k) for x, y in v]
col = {"decagon": (170, 220, 235, 140), "hexagon": (190, 235, 160, 140), "bowtie": (250, 180, 180, 140)}
for kd, v in small:
    d.polygon(px(v), fill=col[kd], outline=(60, 60, 60, 255))
for t in big:
    d.line(px(list(t.vertices) + [t.vertices[0]]), fill=(0, 0, 200, 255), width=3)
img.save(sys.argv[2])
