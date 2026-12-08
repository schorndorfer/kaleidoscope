import json, math, sys, numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import box
from persian_light.persia.girih import grow_patch, tile_template, GirihTile, straps, tile_regions
from persian_light.persia.palettes import PALETTES, LEAD, GIRIH_SLOTS
exec(open(sys.argv[3]).read().split("order = (")[0])  # rules, frame_of, subdivide
rules = json.load(open(sys.argv[1]))["rules"]
pal = PALETTES["Isfahan"]
def hexrgb(h): v = int(h[1:], 16); return ((v >> 16) & 255, (v >> 8) & 255, v & 255)

def draw_rule(kind, size):
    img = Image.new("RGB", size, "white"); d = ImageDraw.Draw(img)
    t = tile_template(kind); c = t.mean(0); span = np.ptp(t, axis=0).max()
    k = 0.9 * min(size) / span
    px = lambda v: [(size[0] / 2 + (x - c[0]) * k, size[1] / 2 - (y - c[1]) * k) for x, y in v]
    col = {"decagon": "#cfeff6", "hexagon": "#d3f0ae", "bowtie": "#ffbbbc"}
    for s in rules[kind]:
        d.polygon(px(s["vertices"]), fill=col[s["kind"]], outline="#333333")
    d.line(px(list(t) + [t[0]]), fill="#111111", width=4)
    return img

def glass(tiles, big, size, scale):
    img = Image.new("RGB", size, hexrgb(LEAD)); d = ImageDraw.Draw(img)
    px = lambda v: [(size[0] / 2 + x * scale, size[1] / 2 - y * scale) for x, y in np.asarray(v)]
    for t in tiles:
        for r in tile_regions(t):
            d.polygon(px(np.asarray(r.polygon.exterior.coords)[:-1]), fill=hexrgb(pal[GIRIH_SLOTS["ground" if r.ground else r.tile_kind]]))
    for t in tiles:
        for a, b in straps(t.vertices):
            d.line(px([a, b]), fill=hexrgb(LEAD), width=max(1, round(0.09 * scale / (2 * 1.618**3))))
    for t in big:  # the large tiles' own strapwork, faint, as Fig. 3C overlays it
        for a, b in straps(t.vertices):
            d.line(px([a, b]), fill=(255, 255, 255), width=3)
    return img

big = grow_patch(box(-1.6, -1.2, 1.6, 1.2), order=("decagon", "bowtie"), center=(0, 0))
subs = subdivide(big)
small = [GirihTile(k[0], vs[0]) for k, vs in subs.items()]
a = draw_rule("decagon", (520, 520)); b = draw_rule("bowtie", (520, 300))
g = glass(small, big, (1040, 760), 300)
out = Image.new("RGB", (1040 + 540, 760), "white"); out.paste(g, (0, 0)); out.paste(a, (1050, 0)); out.paste(b, (1050, 520))
out.save(sys.argv[2]); print("saved", len(big), "large ->", len(small), "small")
