"""The first playable: restore a broken window in the Glass Hall and find the hour its light
was made for (see docs/game-concept.md).

The southernmost orosi door has lost its glass: only shards remain, set in dark glass, and
they show a 12-fold design unlike its neighbours'. The player restores it by choosing a
symmetry and a contact angle; each choice is shown with the surviving shards in place, so a
wrong one shows where it fails to meet them. Restored, the window's light reaches the west
wall beside the niche only on winter mornings, for about half an hour after 7:30 at the
solstice, and there it shows a hidden panel: the stand-in for an inscription.

In the second version (pl-kss.3) the window is mended with a kaleidoscope that lies on the
rim of the hammam's pool: carried up to the hall, it works only while the sun is on the
broken window's shards. Through its eyepiece the shards are mirrored round; its symmetry
sets the mirrors and its angle shapes the star, and the window comes back when both are
right.

The puzzle is its own layout (``first-playable``): the connected spaces with that one arch
split off the hall's glass as a separate pane. The normal world is unchanged.
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Point, Polygon

from persian_light.core.layout import Layout, Room, Vec3, View, window_opening
from persian_light.core.panels import GlassPanel
from persian_light.core.sunlight import lit_through
from persian_light.persia.glass import GlassDesign
from persian_light.persia.hammam import LEVEL as HAMMAM_LEVEL
from persian_light.persia.windows import GLASS_HALL_PANEL

LAYOUT_ID = "first-playable"
BROKEN = 0  # the southernmost orosi door
HALL_EAST, HALL_WEST = 1, 3
PANE_ID = "hall-east-broken"
MAIN_GLASS = "fp-hall-glass"  # the hall's glass with the broken arch left out
SHARDS = "fp-shards"
INSCRIPTION = "fp-inscription"
PALETTE = "Shiraz"
TARGET = GlassDesign("3.12.12", 66, PALETTE)
# Symmetries offered, by the number of points on their largest stars, and the contact
# angles offered for each: 10° apart, far enough that each looks distinct (a star's points go
# from blunt to sharp).
SYMMETRIES = {6: "6.6.6", 8: "4.8.8", 10: "girih", 12: "3.12.12"}
ANGLES = {"6.6.6": (46, 56, 66, 76), "4.8.8": (46, 56, 66, 76),
          "3.12.12": (46, 56, 66, 76), "girih": (40, 50, 60, 70)}  # fmt: skip
DARK = (34, 28, 24)  # the dark glass round the shards: it lets no light through to speak of
# Where the restored window's light shows the inscription: the west wall just south of the
# niche (wall x runs along −z there), at chest height.
INSCRIPTION_CENTRE: Vec3 = (-6.5, 1.1, -2.55)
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


def shards() -> list[Polygon]:
    """The surviving pieces: irregular shards inside the arch, each big enough to hold a
    star or two, seeded so they're the same every build."""
    win = GLASS_HALL_PANEL.windows[BROKEN]
    inside = Polygon(win.outline()).buffer(-0.12)
    rng = np.random.default_rng(7)
    out: list[Polygon] = []
    centres = [(-0.55, 4.3), (0.5, 3.6), (-0.4, 2.5), (0.55, 1.6), (-0.5, 0.8)]
    for cx, cy in centres:
        n = int(rng.integers(5, 8))
        angles = np.sort(rng.uniform(0, 2 * math.pi, n))
        radii = rng.uniform(0.36, 0.58, n)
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


def dark(target: Image.Image) -> Image.Image:
    """The arch filled with dark glass (its frame and transom kept), as before restoring."""
    panel = broken_panel()
    win = GLASS_HALL_PANEL.windows[BROKEN]
    glass = Polygon(win.outline()).buffer(-0.09)
    transom = Polygon([(panel.x0, win.spring - 0.05), (panel.x1, win.spring - 0.05),
                       (panel.x1, win.spring + 0.05), (panel.x0, win.spring + 0.05)])  # fmt: skip
    pane = glass.difference(transom)
    parts = list(getattr(pane, "geoms", [pane]))
    out = target.copy()
    out.paste(
        Image.new("RGBA", target.size, (*DARK, 255)), (0, 0), _arch_mask(panel, parts, target.size)
    )
    return out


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
            east.append(window_opening(PANE_ID, broken_panel(), (SHARDS,)))
        else:
            east.append(o)
    broken_hall: Room = replace(hall, openings={**hall.openings, HALL_EAST: tuple(east)})
    rooms = tuple(broken_hall if r.id == "hall" else r for r in base.rooms)
    win = GLASS_HALL_PANEL.windows[BROKEN]
    start = View(
        "broken",
        "Broken window",
        (-2.0, 1.6, win.center_x + 0.8),  # between the columns, clear of them
        (6.5, 2.4, win.center_x),  # the east wall's x is world z
    )
    inscription = View("inscription", "West wall", (-3.2, 1.6, -3.4), INSCRIPTION_CENTRE)
    return replace(
        base,
        id=LAYOUT_ID,
        name="First playable",
        rooms=rooms,
        views=(start, inscription, *(v for v in base.views if v.id != "vestibule")),
    )


def inscription_lit(layout: Layout, sun: Vec3) -> bool:
    """Does the restored window's light reach the inscription's centre?"""
    hall = layout.room("hall")
    columns = [c for c in layout.all_columns() if hall.polygon.contains(Point(c.center))]
    win = GLASS_HALL_PANEL.windows[BROKEN]
    arch = [tuple(map(float, p)) for p in win.outline()]
    x, y, z = INSCRIPTION_CENTRE
    return lit_through((x + 0.02, y, z), sun, hall.wall_plane(HALL_EAST), arch, columns)


# The sun must stand this high for the kaleidoscope to see by it: where the viewer's sun
# strength passes one half (it ramps up over the first 8° above the horizon).
SEEING_ELEVATION = 4.0
KALEIDOSCOPE_REACH = 1.6  # how close you must stand to take it, m (in plan)


def kaleidoscope_position(layout: Layout) -> Vec3:
    """Where the kaleidoscope lies: on the south rim of the hammam's pool, at its middle."""
    pool = next(p for p in layout.pools if p.base == HAMMAM_LEVEL and p.width == p.length)
    x, z = pool.center
    rim_middle = z - pool.length / 2 - pool.rim_width / 2
    return (x, pool.base + pool.rim_height + 0.04, rim_middle)


def sun_on_shards(layout: Layout, sun: Vec3) -> bool:
    """Is the sun on the broken window, high enough to see by? (The east glass: mornings.)"""
    n = layout.room("hall").wall_plane(HALL_EAST).normal
    facing = sun[0] * n[0] + sun[1] * n[1] + sun[2] * n[2]
    return facing < -0.02 and math.degrees(math.asin(sun[1])) > SEEING_ELEVATION


def puzzle_json(layout: Layout) -> dict[str, Any]:
    """What the viewer needs to run the puzzle."""
    hall = layout.room("hall")
    west = hall.wall_plane(HALL_WEST)
    win = GLASS_HALL_PANEL.windows[BROKEN]
    return {
        "pane": PANE_ID,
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
        # Where the kaleidoscope can read the pattern: each shard and a hand's width round it.
        "shards": [
            [
                [round(x, 4), round(y, 4)]
                for x, y in shard.buffer(0.1).simplify(0.01).exterior.coords[:-1]
            ]
            for shard in shards()
        ],
        "hint": "One window is broken; its shards still hold its pattern.",
        # Said by the space when it matters (pl-kss.4): after looking at the broken window a
        # while without the kaleidoscope, and once the window is whole again.
        "window_hint": "The shards are too few to read by eye. Something to see their pattern"
        " with was carried down to the baths.",
        "restored_hint": "Its light is looking for something in the hall.",
        "solved": "The light finds what was hidden. The way opens.",
    }
