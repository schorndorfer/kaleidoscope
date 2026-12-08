"""Read Lu & Steinhardt's girih subdivision rules (Science 315, 2007, Fig. 3D-E: the Darb-i
Imam shrine, Isfahan, 1453) exactly, from the figure's vector paths.

The figure draws a large bowtie (D) and a large decagon (E) each filled with small girih tiles
(decagons, elongated hexagons, bowties), those along the edge cut by it. Read off the PDF
(pdf_polygons.py), the large edge is 34.03 page units in both and the small edge 4.018: a
ratio of 8.469, which is 2φ³ = 8.472 to the drawing's precision. Here each piece is fitted
with a whole girih tile (the core's templates, turned in steps of 36° from the large tile's
edges), and then every vertex is solved for at once so that every small edge has exactly
the small length and one of the ten directions: the residual of that solve says whether the
reading is consistent. The result is each rule as whole small tiles, in the frame of the
core's large tile (girih.tile_template, unit edge).

    uv run python -I prototypes/girih_subdivision/digitize.py <polys.json> <out.json> [<overlay.png>]

where polys.json is pdf_polygons.py's output for the paper's page 4.
"""

from __future__ import annotations

import json
import math
import sys

import numpy as np
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from persian_light.persia.girih import tile_template

PHI = (1 + math.sqrt(5)) / 2
RATIO = 2 * PHI**3  # large edge / small edge
COLOURS = {(0.827, 0.949, 0.682): "hexagon", (1.0, 0.733, 0.737): "bowtie", (0.824, 0.949, 0.965): "decagon"}
PANELS = {"decagon": (250, 372, 100, 230), "bowtie": (30, 140, 105, 170)}  # page boxes of E and D


def pieces(polys: list[dict], box: tuple[float, float, float, float]) -> list[tuple[str, np.ndarray]]:
    x0, x1, y0, y1 = box
    out = []
    for p in polys:
        kind = COLOURS.get(tuple(p["fill"]) if p["fill"] else None)
        v = np.array(p["points"])
        c = v.mean(axis=0)
        if kind and x0 <= c[0] <= x1 and y0 <= c[1] <= y1:
            out.append((kind, np.array(Polygon(v).simplify(0.02).exterior.coords)[:-1]))
    return out


def outline(ps: list[tuple[str, np.ndarray]]) -> Polygon:
    """The large tile: its pieces' union (the figure clips them to it), counter-clockwise as
    the core's templates run."""
    return orient(unary_union([Polygon(v).buffer(0.2) for _, v in ps]).buffer(-0.2).simplify(0.3), 1.0)


def frame(kind: str, big: Polygon) -> tuple[np.ndarray, float, float]:
    """The large tile's template placed on its drawn outline: the similarity taking template
    coordinates (unit edge) to page coordinates, as (offset, scale, angle)."""
    t = tile_template(kind)
    drawn = np.array(big.exterior.coords)[:-1]
    best = None
    if True:
        for k in range(len(drawn)):
            for j in range(len(t)):
                # Match template edge j (t[j] -> t[j+1]) to a drawn edge k.
                a, b = drawn[k], drawn[(k + 1) % len(drawn)]
                scale = np.linalg.norm(b - a) / np.linalg.norm(t[(j + 1) % len(t)] - t[j])
                ang = math.atan2(*(b - a)[::-1]) - math.atan2(*(t[(j + 1) % len(t)] - t[j])[::-1])
                rot = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
                placed = (t - t[j]) @ rot.T * scale + a
                err = max(min(np.linalg.norm(drawn - p, axis=1)) for p in placed)
                if best is None or err < best[0]:
                    best = (err, a - (t[j] @ rot.T) * scale, scale, ang)
    err, off, scale, ang = best
    assert err < 0.6, f"large {kind} doesn't fit its outline ({err:.2f})"
    return off, scale, ang


def to_frame(p: np.ndarray, off: np.ndarray, scale: float, ang: float) -> np.ndarray:
    rot = np.array([[math.cos(-ang), -math.sin(-ang)], [math.sin(-ang), math.cos(-ang)]])
    return ((p - off) @ rot.T) / scale


def fit(kind: str, piece: np.ndarray, big: Polygon, e: float, base: float) -> tuple[np.ndarray, float]:
    """A whole small tile of `kind` (edge e) laid on a drawn piece: the template turned in steps
    of 36° (the large tile's edges are along multiples of 36° in its frame) and moved so its
    vertices land on the piece's corners that aren't cuts by the large tile's edge. `base` is
    the large tile's angle on the page: the small tiles' edges run along it, in steps of 36°."""
    edge_line = big.exterior.buffer(0.02 * e)
    own = np.array([p for p in piece if not edge_line.contains(Polygon([p, p + 1e-6, p + [0, 1e-6]]).centroid)])
    if len(own) == 0:
        own = piece
    t0 = tile_template(kind, e)
    best = None
    for r in range(10):
        a = base + r * math.pi / 5
        rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        t = t0 @ rot.T
        for mirror in (False, True):
            tt = t * [1, -1] if mirror else t
            for j in range(len(tt)):
                shift = own[0] - tt[j]
                placed = tt + shift
                # refine: least squares over each drawn corner's nearest template vertex
                near = np.array([placed[np.argmin(np.linalg.norm(placed - p, axis=1))] for p in own])
                shift += (own - near).mean(axis=0)
                placed = tt + shift
                err = max(min(np.linalg.norm(placed - p, axis=1)) for p in own)
                inside = Polygon(placed).buffer(0.15 * e).contains(Polygon(piece).buffer(-0.15 * e))
                if inside and (best is None or err < best[1]):
                    best = (placed, err)
    assert best is not None, f"no {kind} fits a piece"
    return best


def exact(tiles: list[tuple[str, np.ndarray]], e: float, base: float) -> tuple[list[tuple[str, np.ndarray]], float]:
    """Solve every vertex at once: each tile edge exactly length e along the nearest of the ten
    directions, the vertices shared between tiles merged; anchored at the tiles' mean. Returns
    the solved tiles and the largest change a vertex made (the reading's error)."""
    pts: list[np.ndarray] = []
    index = []
    for _, v in tiles:
        ids = []
        for p in v:
            k = next((i for i, q in enumerate(pts) if np.linalg.norm(q - p) < 0.25 * e), None)
            if k is None:
                pts.append(p.copy())
                k = len(pts) - 1
            ids.append(k)
        index.append(ids)
    n = len(pts)
    rows, rhs = [], []
    for ids in index:
        for i in range(len(ids)):
            a, b = ids[i], ids[(i + 1) % len(ids)]
            d = pts[b] - pts[a]
            ang = base + round((math.atan2(d[1], d[0]) - base) / (math.pi / 5)) * (math.pi / 5)
            step = e * np.array([math.cos(ang), math.sin(ang)])
            for c in range(2):
                row = np.zeros(2 * n)
                row[2 * b + c], row[2 * a + c] = 1, -1
                rows.append(row)
                rhs.append(step[c])
    # Anchor: the vertices' mean stays where it is.
    mean = np.mean(pts, axis=0)
    for c in range(2):
        row = np.zeros(2 * n)
        row[c::2] = 1 / n
        rows.append(row)
        rhs.append(mean[c])
    sol, *_ = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)
    solved = sol.reshape(-1, 2)
    resid = float(np.abs(np.array(rows) @ sol - np.array(rhs)).max())
    moved = float(np.max(np.linalg.norm(solved - np.array(pts), axis=1)))
    return [(k, solved[ids]) for (k, _), ids in zip(tiles, index, strict=True)], max(resid, 0.0) if resid > 1e-9 else moved


def main() -> None:
    polys = json.load(open(sys.argv[1]))
    out = {"ratio": "2 phi^3", "source": "Lu & Steinhardt, Science 315 (2007) 1106, Fig. 3D-E", "rules": {}}
    for kind, box in PANELS.items():
        ps = pieces(polys, box)
        big = outline(ps)
        off, scale, ang = frame(kind, big)
        e_page = scale / RATIO
        whole = []
        worst = 0.0
        for k, v in ps:
            placed, err = fit(k, v, big, e_page, ang)
            worst = max(worst, err / e_page)
            whole.append((k, placed))
        # The same small tile can come from two pieces (none here: each is drawn once); merge.
        uniq: dict[tuple[str, int, int], np.ndarray] = {}
        for k, v in whole:
            c = v.mean(axis=0)
            uniq.setdefault((k, round(c[0] / (0.3 * e_page)), round(c[1] / (0.3 * e_page))), v)
        solved, moved = exact([(k, v) for (k, *_), v in uniq.items()], e_page, ang)
        tiles = [(k, to_frame(v, off, scale, ang)) for k, v in solved]
        e = 1 / RATIO
        # The solve keeps the drawing's mean position, a few thousandths of an edge off; both
        # rules are fully symmetric (the decagon's under all ten turns and mirrors, the
        # bowtie's under its four), so their small tiles centre exactly on the large tile's
        # centre: move them there.
        centre = tile_template(kind).mean(axis=0)
        mean = np.mean([v.mean(axis=0) for _, v in tiles], axis=0)
        tiles = [(k, v + (centre - mean)) for k, v in tiles]
        print(f"  {kind}: re-centred by {np.linalg.norm(centre - mean) / e:.4f} e")
        # Checks: whole tiles don't overlap, and together cover the large tile.
        polysm = [Polygon(v) for _, v in tiles]
        overlap = sum(polysm[i].intersection(polysm[j]).area for i in range(len(polysm)) for j in range(i + 1, len(polysm)) if polysm[i].intersects(polysm[j]))
        large = Polygon(tile_template(kind))
        cover = unary_union(polysm).intersection(large).area / large.area
        print(f"{kind}: {len(ps)} pieces -> {len(tiles)} whole tiles; fit within {worst:.3f} e; solve moved vertices {moved / e_page:.3f} e;"
              f" overlap {overlap / (e * e):.2e} e²; covers {cover:.5f} of the large tile")
        out["rules"][kind] = [{"kind": k, "vertices": np.round(v, 9).tolist()} for k, v in tiles]
    json.dump(out, open(sys.argv[2], "w"), indent=1)


if __name__ == "__main__":
    main()
