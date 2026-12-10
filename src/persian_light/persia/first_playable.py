"""The first playable: restore a broken window in the Glass Hall and find the hour its light
was made for (see docs/game-concept.md).

One orosi door, the second south of the open one, has lost its glass: the arch stands empty,
the court seen through it, plain sunlight coming in, and the shards lie on the floor at its
foot. They show a 12-fold design unlike its neighbours'. The player restores it by choosing
a symmetry and a contact angle; each choice is shown with a surviving shard in place, so a
wrong one shows where it fails to meet it. Restored, the window's light reaches the west
wall just north of the niche only on late-winter mornings (mid-January to mid-February,
from about 7:25 to 8:00), and there it shows a hidden panel: the stand-in for an
inscription. In deep winter the court's south wall and the dome chamber shade the hall's
southern windows, so the window and the date were found by tracing the light past them
(``Layout.massing``).

In the second version (pl-kss.3) the window is mended with a kaleidoscope that lies on the
rim of the hammam's pool: carried up to the hall, it works only while the sun, coming
through the empty arch, falls on the shards at its foot. Through its eyepiece a shard is
mirrored round; its symmetry sets the mirrors and its angle shapes the star, and the window
comes back when both are right.

The puzzle is its own layout (``first-playable``): the connected spaces with that one arch
split off the hall's glass as a separate pane. The normal world is unchanged.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from persian_light.core.frame import engine_vector
from persian_light.core.layout import Layout, Room, Vec3, View, window_opening
from persian_light.core.panels import GlassPanel
from persian_light.core.sunlight import lit_through
from persian_light.persia.glass import GlassDesign, render_glass
from persian_light.persia.hammam import LEVEL as HAMMAM_LEVEL
from persian_light.persia.windows import GLASS_HALL_PANEL

LAYOUT_ID = "first-playable"
BROKEN = 2  # the second orosi door south of the open one
# The dome chamber's doorway (both sides, at both faces of its wall) is shut until the window
# is mended: the way that opens. (Not the hall's own door: the kaleidoscope is down in the
# hammam, through the court.)
SHUT_DOORS = ("court-south-door", "dome-passage-court", "dome-passage-in", "dome-door")
# The first playable starts on 1 February at 9:45. That morning the shards are sunlit about
# 7:50-9:35 and 10:25-11:40, the dome chamber's shadow passing over them between (so at the
# start they're in it), and the panel is lit about 7:20-8:00.
START_DAY, START_HOUR = 32, 9.75
HALL_EAST, HALL_WEST = 1, 3
PANE_ID = "hall-east-broken"
MAIN_GLASS = "fp-hall-glass"  # the hall's glass with the broken arch left out
OPEN = "fp-open"  # the empty arch: clear, so plain sunlight comes through it
FLOOR_SHARDS = "fp-floor-shards"  # the shards lying on the floor at its foot
FLOOR_Y = 0.02  # just above the floor and the carpets
INSCRIPTION = "fp-inscription"
PALETTE = "Shiraz"
TARGET = GlassDesign("3.12.12", 66, PALETTE)
# Symmetries offered, by the number of points on their largest stars, and the contact
# angles offered for each: 10° apart, far enough that each looks distinct (a star's points go
# from blunt to sharp).
SYMMETRIES = {6: "6.6.6", 8: "4.8.8", 10: "girih", 12: "3.12.12"}
ANGLES = {"6.6.6": (46, 56, 66, 76), "4.8.8": (46, 56, 66, 76),
          "3.12.12": (46, 56, 66, 76), "girih": (40, 50, 60, 70)}  # fmt: skip
# Open sky passes half the brightness of sun through clear glass in the viewer (SKY_SUN):
# sRGB 188 is linear 0.5.
CLEAR = (188, 188, 188)
# Where the restored window's light shows the inscription: the west wall just north of the
# niche (wall x runs along −z there), at hip height.
INSCRIPTION_CENTRE: Vec3 = (-6.5, 1.0, 3.5)
INSCRIPTION_SIZE = (1.1, 0.9)  # width along the wall, height


def candidate_id(tiling: str, angle: float) -> str:
    return f"fp-{tiling.replace('.', '')}-{angle:g}"


def candidates() -> dict[str, GlassDesign]:
    """Every design the player can choose, by asset id; the target is one of them."""
    return {
        candidate_id(t, a): GlassDesign(t, a, PALETTE)
        for t in SYMMETRIES.values()
        for a in ANGLES[t]
    }


def broken_panel() -> GlassPanel:
    """The broken arch on its own: a panel round it, in the hall's east-wall coordinates."""
    win = GLASS_HALL_PANEL.windows[BROKEN]
    half = win.width / 2 + 0.2
    return GlassPanel(
        win.center_x - half,
        win.center_x + half,
        GLASS_HALL_PANEL.y0,
        GLASS_HALL_PANEL.y1,
        (win,),
        px_per_m=100,
    )


def main_panel() -> GlassPanel:
    """The hall's glass panel with the broken arch (and the open door) left clear."""
    return replace(GLASS_HALL_PANEL, doors=(*GLASS_HALL_PANEL.doors, BROKEN))


# Where each shard was in the arch (from its centre, its springing's height) and where it lies
# now: on the floor at the arch's foot, turned, where the sun through the empty arch falls on
# mornings.
SHARD_SOURCES = [(-0.55, 4.3), (0.5, 3.6), (-0.4, 2.5), (0.55, 1.6), (-0.5, 0.8), (0.3, 2.9)]
_SHARD_LIE = [((6.15, -0.45), 0.6), ((5.75, 0.0), 2.1), ((6.18, 0.4), 4.0),
              ((5.72, 0.85), 1.2), ((6.15, 1.2), 5.1), ((5.7, -0.75), 3.0)]  # fmt: skip
# Plan x, and z from the broken window's middle (the east wall's x is world z).
SHARD_FLOOR = [
    ((x, GLASS_HALL_PANEL.windows[BROKEN].center_x + dz), angle) for (x, dz), angle in _SHARD_LIE
]


def shards() -> list[Polygon]:
    """The surviving pieces, where they were in the arch (wall coordinates): irregular
    shards about half a metre across, each holding part of a star, seeded so they're the
    same every build."""
    win = GLASS_HALL_PANEL.windows[BROKEN]
    inside = Polygon(win.outline()).buffer(-0.12)
    rng = np.random.default_rng(7)
    out: list[Polygon] = []
    for cx, cy in SHARD_SOURCES:
        n = int(rng.integers(5, 8))
        angles = np.sort(rng.uniform(0, 2 * math.pi, n))
        radii = rng.uniform(0.2, 0.32, n)
        ring = [
            (win.center_x + cx + r * math.cos(t), cy + r * math.sin(t))
            for t, r in zip(angles, radii, strict=True)
        ]
        shard = Polygon(ring).buffer(0).intersection(inside)
        if not shard.is_empty:
            out.append(shard)
    return out


def _arch_mask(panel: GlassPanel, polygons: list[Polygon], size: tuple[int, int]) -> Image.Image:
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    for poly in polygons:
        draw.polygon([tuple(p) for p in panel.to_px(np.asarray(poly.exterior.coords))], fill=255)
    return mask


def with_shards(base: Image.Image, target: Image.Image) -> Image.Image:
    """``base`` with the surviving shards of ``target`` set into it."""
    panel = broken_panel()
    out = base.copy()
    out.paste(target, (0, 0), _arch_mask(panel, shards(), base.size))
    return out


def render_open() -> Image.Image:
    """The empty arch, as light sees it: clear over the arch's whole shape (no frame), so plain
    sunlight comes through it exactly where the opening is. The viewer doesn't draw it."""
    panel = broken_panel()
    win = GLASS_HALL_PANEL.windows[BROKEN]
    image = Image.new("RGBA", panel.size_px, (*CLEAR, 0))
    mask = _arch_mask(panel, [Polygon(win.outline())], panel.size_px)
    image.paste(Image.new("RGBA", panel.size_px, (*CLEAR, 255)), (0, 0), mask)
    return image


def _turn(v: tuple[float, float], angle: float) -> tuple[float, float]:
    c, s = math.cos(angle), math.sin(angle)
    return (c * v[0] - s * v[1], s * v[0] + c * v[1])


def floor_to_window(i: int, x: float, z: float) -> tuple[float, float]:
    """A point on shard ``i`` lying on the floor (plan x, z) → where it was in the arch."""
    (fx, fz), angle = SHARD_FLOOR[i]
    c = shards()[i].centroid
    dx, dy = _turn((x - fx, z - fz), -angle)
    return (c.x + dx, c.y + dy)


def floor_shards() -> list[Polygon]:
    """The shards where they lie on the floor (plan x, z): each moved and turned whole."""
    out = []
    for shard, ((fx, fz), angle) in zip(shards(), SHARD_FLOOR, strict=True):
        c = shard.centroid
        ring = []
        for x, y in shard.exterior.coords[:-1]:
            dx, dz = _turn((x - c.x, y - c.y), angle)
            ring.append((fx + dx, fz + dz))
        out.append(Polygon(ring))
    return out


def floor_rect() -> tuple[float, float, float, float]:
    """The floor texture's rectangle (x0, x1, z0, z1), round all the shards with a margin."""
    x0, z0, x1, z1 = unary_union(floor_shards()).bounds
    pad = 0.05
    return (x0 - pad, x1 + pad, z0 - pad, z1 + pad)


def render_floor_shards(px_per_m: int = 200) -> Image.Image:
    """The shards on the floor, cut from the target design: image right is plan +x, image
    down is plan +z (as a floor quad laid in the viewer maps it)."""
    panel = replace(broken_panel(), px_per_m=px_per_m)
    target = np.asarray(render_glass(panel, TARGET))
    x0, x1, z0, z1 = floor_rect()
    w, h = round((x1 - x0) * px_per_m), round((z1 - z0) * px_per_m)
    xs = x0 + (np.arange(w) + 0.5) / px_per_m
    zs = z0 + (np.arange(h) + 0.5) / px_per_m
    X, Z = np.meshgrid(xs, zs)
    out = np.zeros((h, w, 4), dtype=np.uint8)
    for i, poly in enumerate(floor_shards()):
        inside = shapely.contains_xy(poly, X, Z)
        (fx, fz), angle = SHARD_FLOOR[i]
        c = shards()[i].centroid
        cos, sin = math.cos(-angle), math.sin(-angle)
        dx, dz = X[inside] - fx, Z[inside] - fz
        wx = c.x + cos * dx - sin * dz
        wy = c.y + sin * dx + cos * dz
        px = panel.to_px(np.column_stack([wx, wy])).astype(int)
        px[:, 0] = px[:, 0].clip(0, target.shape[1] - 1)
        px[:, 1] = px[:, 1].clip(0, target.shape[0] - 1)
        out[inside] = target[px[:, 1], px[:, 0]]
        out[inside, 3] = 255
    return Image.fromarray(out, "RGBA")


def render_inscription(px_per_m: int = 300) -> Image.Image:
    """The hidden panel: a pointed cartouche in a cobalt frame round an eight-pointed star,
    with smaller stars either side. A stand-in for an inscription (no script is invented)."""
    w, h = (round(s * px_per_m) for s in INSCRIPTION_SIZE)
    ss = 3
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    W, H = w * ss, h * ss
    ivory, cobalt, gold = (236, 226, 204, 255), (47, 93, 158, 255), (205, 160, 60, 255)

    def cartouche(inset: float) -> list[tuple[float, float]]:
        x0, x1, y0, y1 = inset, W - inset, H * 0.18 + inset, H * 0.82 - inset
        mid = (y0 + y1) / 2
        return [(x0 + (y1 - y0) / 2, y0), (x1 - (y1 - y0) / 2, y0), (x1, mid),
                (x1 - (y1 - y0) / 2, y1), (x0 + (y1 - y0) / 2, y1), (x0, mid)]  # fmt: skip

    d.polygon(cartouche(0), fill=cobalt)
    d.polygon(cartouche(W * 0.035), fill=ivory)

    def star(cx: float, cy: float, r: float, fill) -> None:
        inner = r * math.cos(math.pi / 4) / math.cos(math.pi / 8)
        radii = [r if k % 2 == 0 else inner for k in range(16)]
        pts = [
            (cx + q * math.cos(k * math.pi / 8), cy + q * math.sin(k * math.pi / 8))
            for k, q in enumerate(radii)
        ]
        d.polygon(pts, fill=fill)

    star(W / 2, H / 2, H * 0.24, cobalt)
    star(W / 2, H / 2, H * 0.13, gold)
    for x in (W * 0.24, W * 0.76):
        star(x, H / 2, H * 0.09, gold)
    return img.resize((w, h), Image.Resampling.LANCZOS)


def first_playable(base: Layout) -> Layout:
    """``base`` (the connected spaces) with the broken arch split off the hall's glass."""
    hall = base.room("hall")
    east = []
    for o in hall.openings[HALL_EAST]:
        if o.kind == "window":
            east.append(window_opening(o.id, main_panel(), (MAIN_GLASS,)))
            east.append(window_opening(PANE_ID, broken_panel(), (OPEN,)))
        else:
            east.append(o)
    broken_hall: Room = replace(hall, openings={**hall.openings, HALL_EAST: tuple(east)})
    rooms = tuple(_shut(broken_hall if r.id == "hall" else r) for r in base.rooms)
    win = GLASS_HALL_PANEL.windows[BROKEN]
    start = View(
        "broken",
        "Broken window",
        (0.8, 1.6, win.center_x + 0.6),  # between the column rows, the arch whole in view
        (6.5, 0.9, win.center_x + 0.4),  # the empty arch, and the floor at its foot
    )
    inscription = View("inscription", "West wall", (-3.2, 1.6, -3.4), INSCRIPTION_CENTRE)
    return replace(
        base,
        id=LAYOUT_ID,
        name="First playable",
        rooms=rooms,
        # No view inside the dome chamber: the buttons would carry you past its shut door.
        views=(
            start,
            inscription,
            *(
                v
                for v in base.views
                if v.id != "vestibule"
                and not base.room("dome").polygon.contains(Point(v.eye[0], v.eye[2]))
            ),
        ),
    )


def _shut(room: Room) -> Room:
    """``room`` with the doors in SHUT_DOORS shut."""
    openings = {
        index: tuple(replace(o, shut=True) if o.id in SHUT_DOORS else o for o in ops)
        for index, ops in room.openings.items()
    }
    return replace(room, openings=openings)


def _through_arch(layout: Layout, sun: Vec3, point: Vec3) -> bool:
    """Does the sun reach ``point`` through the broken arch, past the hall's columns and the
    buildings round the court?"""
    hall = layout.room("hall")
    columns = [c for c in layout.all_columns() if hall.polygon.contains(Point(c.center))]
    arch = [tuple(map(float, p)) for p in GLASS_HALL_PANEL.windows[BROKEN].outline()]
    plane = hall.wall_plane(HALL_EAST)
    return lit_through(point, sun, plane, arch, columns, layout.massing())


def inscription_lit(layout: Layout, sun: Vec3) -> bool:
    """Does the restored window's light reach the inscription's centre?"""
    x, y, z = INSCRIPTION_CENTRE
    return _through_arch(layout, sun, (x + 0.02, y, z))


# The sun must stand this high for the kaleidoscope to see by it: where the viewer's sun
# strength passes one half (it ramps up over the first 8° above the horizon).
SEEING_ELEVATION = 4.0
KALEIDOSCOPE_REACH = 1.6  # how close you must stand to take it, m (in plan)


def kaleidoscope_position(layout: Layout) -> Vec3:
    """Where the kaleidoscope lies: on the south rim of the hot hall's pool, at its middle
    (not the cold hall's, which is square too)."""
    hall = layout.room("hammam").polygon
    pool = next(
        p
        for p in layout.pools
        if p.base == HAMMAM_LEVEL and p.width == p.length and hall.covers(p.footprint)
    )
    x, z = pool.center
    rim_middle = z - pool.length / 2 - pool.rim_width / 2
    return (x, pool.base + pool.rim_height + 0.04, rim_middle)


def shard_lit(layout: Layout, sun: Vec3, x: float, z: float) -> bool:
    """Does the sun, through the empty arch, fall on the floor at (x, z), high enough to see
    by?"""
    if math.degrees(math.asin(sun[1])) <= SEEING_ELEVATION:
        return False
    return _through_arch(layout, sun, (x, FLOOR_Y, z))


def sun_on_shards(layout: Layout, sun: Vec3) -> bool:
    """Is the sun through the empty arch on any of the shards at its foot? (Mornings.)"""
    return any(shard_lit(layout, sun, fx, fz) for (fx, fz), _ in SHARD_FLOOR)


def puzzle_json(layout: Layout) -> dict[str, Any]:
    """What the viewer needs to run the puzzle."""
    hall = layout.room("hall")
    west = hall.wall_plane(HALL_WEST)
    win = GLASS_HALL_PANEL.windows[BROKEN]
    return {
        "pane": PANE_ID,
        "start": {"day": START_DAY, "hour": START_HOUR},
        "target": candidate_id(TARGET.tiling, TARGET.contact_angle),
        "symmetries": [
            {
                "points": n,
                "tiling": t,
                "candidates": [{"angle": a, "asset": candidate_id(t, a)} for a in ANGLES[t]],
            }
            for n, t in SYMMETRIES.items()
        ],
        "arch": [[round(float(x), 4), round(float(y), 4)] for x, y in win.outline()],
        "inscription": {
            "asset": INSCRIPTION,
            "center": list(INSCRIPTION_CENTRE),
            "normal": list(west.normal),
            "u": list(west.u),
            "size": list(INSCRIPTION_SIZE),
        },
        "kaleidoscope": {
            "position": list(kaleidoscope_position(layout)),
            "reach": KALEIDOSCOPE_REACH,
            "seeing_elevation": SEEING_ELEVATION,
        },
        "open": OPEN,
        # The shards on the floor: each outline (plan x, z, a hand's width round it, where the
        # kaleidoscope can read it), and how it lies: a point there maps back into the arch as
        # window = window_centre + turn(−angle)·(point − floor_centre).
        "floor": {"asset": FLOOR_SHARDS, "rect": list(floor_rect()), "y": FLOOR_Y},
        "shards": [
            {
                "ring": [
                    [round(x, 4), round(z, 4)]
                    for x, z in poly.buffer(0.06).simplify(0.01).exterior.coords[:-1]
                ],
                "floor": list(SHARD_FLOOR[i][0]),
                "angle": SHARD_FLOOR[i][1],
                "window": [round(shards()[i].centroid.x, 4), round(shards()[i].centroid.y, 4)],
            }
            for i, poly in enumerate(floor_shards())
        ],
        "hint": "One window is broken; its shards lie at its foot.",
        # Said by the space when it matters (pl-kss.4): after looking at the broken window a
        # while without the kaleidoscope, and once the window is whole again.
        "window_hint": "The shards are too few to read the window's pattern by eye. Something"
        " to see it with was carried down to the baths.",
        "restored_hint": "Its light is looking for something in the hall.",
        "solved": "The light finds what was hidden. Across the court, a door swings open.",
        "opens": list(SHUT_DOORS),
    }


def engine_puzzle_json(authored: Layout) -> dict[str, Any]:
    """``puzzle_json`` carried into the renderers' frame (``core.frame``, pl-5xc), for the
    layout ``to_engine(authored)``: plan z and wall x reflected. The inscription keeps a
    right-handed frame (u → −Ru), so it reads; a shard's turn back into the arch, from a
    floor reflected in z to a wall reflected in x, becomes −(angle + π). The build mirrors
    the puzzle's glass images left to right and the floor's top to bottom to match."""
    data = puzzle_json(authored)
    data["arch"] = [[-x, y] for x, y in reversed(data["arch"])]
    ins = data["inscription"]
    ins["center"] = list(engine_vector(ins["center"]))
    ins["normal"] = list(engine_vector(ins["normal"]))
    ins["u"] = [-c for c in engine_vector(ins["u"])]
    kal = data["kaleidoscope"]
    kal["position"] = list(engine_vector(kal["position"]))
    x0, x1, z0, z1 = data["floor"]["rect"]
    data["floor"]["rect"] = [x0, x1, -z1, -z0]
    for s in data["shards"]:
        s["ring"] = [[x, -z] for x, z in reversed(s["ring"])]
        s["floor"] = [s["floor"][0], -s["floor"][1]]
        s["angle"] = math.remainder(-(s["angle"] + math.pi), 2 * math.pi)
        s["window"] = [-s["window"][0], s["window"][1]]
    return data
