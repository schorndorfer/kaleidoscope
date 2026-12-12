"""Stained-glass textures: a star pattern masked to arch windows, with lead and a wood frame.

The PNG is transparent outside the windows. Renderers use it both to draw the glass and
to colour the sunlight that passes through it.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw
from shapely.geometry import box

from persian_light.core.panels import GlassPanel
from persian_light.persia import girih_subdivision, penrose
from persian_light.persia.girih import grow_patch, straps, tile_regions
from persian_light.persia.palettes import (
    LEAD,
    PALETTES,
    WOOD,
    cell_colors,
    girih_color,
    hex_to_rgb,
    jitter_factor,
    shade,
)
from persian_light.persia.pattern import edge_for_radius, star_pattern

GIRIH = "girih"
PENROSE = "penrose"
DARB_I_IMAM = "darb-i-imam"  # girih subdivided, two scales at once (girih_subdivision.py)
DECAGON_CIRCUMRADIUS = 1 / (2 * np.sin(np.pi / 10))  # for unit edges
# Pixel sizes in a design (star radius, lead and frame widths) are given at this resolution
# and scale with the panel's ``px_per_m``, so a sharper panel shows the same glass.
REFERENCE_PX_PER_M = 100


@dataclass(frozen=True)
class GlassDesign:
    """A glass design: an Archimedean tiling with Hankin stars, or ``tiling="girih"``.

    For girih, ``contact_angle`` is the strap angle (54° is the traditional one) and
    ``star_radius_px`` sizes the decagons. For ``tiling="penrose"`` (Penrose rhombs, pl-rgs)
    ``star_radius_px`` is the rhombs' edge. For ``tiling="darb-i-imam"`` (girih within girih,
    pl-1gd) it sizes the small decagons, and the large ones are 2φ³ times bigger.
    """

    tiling: str
    contact_angle: float
    palette: str
    star_radius_px: float = 34.0  # circumradius of the largest polygon, px at 100 px/m


def _poly(draw: ImageDraw.ImageDraw, pts: np.ndarray, **kw) -> None:
    draw.polygon([tuple(p) for p in pts], **kw)


def _closed_line(draw: ImageDraw.ImageDraw, pts: np.ndarray, width: float, fill) -> None:
    seq = [tuple(p) for p in pts] + [tuple(pts[0])]
    draw.line(seq, fill=fill, width=max(1, round(width)), joint="curve")


# Metres, shared by the original glazing and the drafting table's wood overlay.
STILE = 0.10
FOOT = 0.52
RAIL_DROP = 0.60


@lru_cache(maxsize=4)
def _sash_chain(width: int, height: int, *, gold_centre: bool) -> Image.Image:
    """Two complete flowers interlock with half flowers along the edges of a leaf."""
    blue, gold, red, green = "#1354dc", "#ffbe36", "#ee113a", "#00b978"
    image = Image.new("RGBA", (width, height), red)
    draw = ImageDraw.Draw(image)
    lead = max(1, round(width * 0.021))

    def pane(points: list[tuple[float, float]], colour: str) -> None:
        draw.polygon(points, fill=colour)
        draw.line([*points, points[0]], fill=WOOD, width=lead, joint="curve")

    def flower(x: float, y: float, core: str, collar: str) -> None:
        def point(step: int, radius: float) -> tuple[float, float]:
            angle = np.pi * step / 10
            return x + width * radius * np.cos(angle), y + height / 4 * radius * np.sin(angle)

        for i in range(0, 20, 2):
            a, tip, b = point(i, 0.19), point(i + 1, 0.28), point(i + 2, 0.19)
            u, v = point(i, 0.39), point(i + 2, 0.39)
            pane([(x, y), a, tip, b], core)
            pane([a, u, point(i + 1, 0.49), v, b, tip], collar)
        pane([point(i, 0.095 if i % 2 else 0.05) for i in range(20)], WOOD)

    # The ends of each chain are clipped at the wood. Mirror the colour
    # sequence between the outer pair of leaves and the middle pair.
    for y in (0, height):
        flower(width / 2, y, gold, blue)
    for x in (0, width):
        flower(x, height / 2, gold, red if not gold_centre else green)
    for y in (height / 4, 3 * height / 4):
        flower(width / 2, y, gold if gold_centre else blue, green if not gold_centre else red)

    # A pair of blue kites joins the two central half flowers.
    for direction in (-1, 1):
        pane(
            [
                (width * x, height * (0.5 + direction * y))
                for x, y in ((0.5, 0), (0.38, 0.061), (0.5, 0.123), (0.62, 0.061))
            ],
            blue,
        )
    for row in range(4):
        for col in (0.16, 0.84):
            centre = (width * col, height * (row + 0.5) / 4)
            star = []
            for i in range(10):
                angle = i * np.pi / 5
                r = width * (0.12 if i % 2 else 0.061)
                star.append((centre[0] + r * np.cos(angle), centre[1] + r * np.sin(angle)))
            pane(star, gold)
    return image


def _draw_sashes(img: Image.Image, panel: GlassPanel, ss: int) -> None:
    """Paint the original panes under the wood, before the arch mask is applied."""
    m = panel.px_per_m * ss
    for index, win in enumerate(panel.windows):
        if index in panel.doors:
            continue
        pitch = win.width / 4
        top, bottom = win.spring - RAIL_DROP, win.bottom + FOOT
        for leaf in range(4):
            left = win.center_x + (leaf - 2) * pitch + STILE
            origin = panel.to_px(np.array([[left, top]]))[0] * ss
            pane = _sash_chain(
                round((pitch - 2 * STILE) * m),
                round((top - bottom) * m),
                gold_centre=leaf in (1, 2),
            )
            img.paste(pane, tuple(round(v) for v in origin))


def render_glass(
    panel: GlassPanel, design: GlassDesign, *, supersample: int = 2, floral_sashes: bool = False
) -> Image.Image:
    """Render the glass for ``panel`` as an RGBA image of ``panel.size_px``."""
    ss = supersample
    k = ss * panel.px_per_m / REFERENCE_PX_PER_M  # design pixels → canvas pixels
    w, h = panel.size_px
    W, H = w * ss, h * ss

    # Pattern lives in pixel space, centred on the middle window's springline.
    origin = pattern_origin(panel) * ss

    img = Image.new("RGBA", (W, H), (*hex_to_rgb(LEAD), 255))
    d = ImageDraw.Draw(img)
    if design.tiling == GIRIH:
        _draw_girih(d, design, W, H, origin, k)
    elif design.tiling == PENROSE:
        _draw_penrose(d, design, W, H, origin, k)
    elif design.tiling == DARB_I_IMAM:
        _draw_darb_i_imam(d, design, W, H, origin, k)
    else:
        _draw_hankin(d, design, W, H, origin, k)
    if floral_sashes:
        _draw_sashes(img, panel, ss)
    _mask_and_frame(img, panel, ss, k, design.palette)
    return img.resize((w, h), Image.Resampling.LANCZOS) if ss > 1 else img


def render_pattern(
    design: GlassDesign, size_px: tuple[int, int], *, supersample: int = 2
) -> Image.Image:
    """The bare pattern, unmasked and unframed: coloured glass and dark lead, filling an
    image of ``size_px``, centred. For a pierced, glazed lamp shade (the hub's shadow lamp):
    wrapped round the shade, the glass colours the light and the lead throws its lines."""
    ss = supersample
    w, h = size_px
    W, H = w * ss, h * ss
    img = Image.new("RGBA", (W, H), (*hex_to_rgb(LEAD), 255))
    d = ImageDraw.Draw(img)
    origin = np.array([W / 2, H / 2])
    if design.tiling == GIRIH:
        _draw_girih(d, design, W, H, origin, ss)
    elif design.tiling == PENROSE:
        _draw_penrose(d, design, W, H, origin, ss)
    elif design.tiling == DARB_I_IMAM:
        _draw_darb_i_imam(d, design, W, H, origin, ss)
    else:
        _draw_hankin(d, design, W, H, origin, ss)
    return img.resize((w, h), Image.Resampling.LANCZOS) if ss > 1 else img


def _draw_hankin(d, design: GlassDesign, W: int, H: int, origin: np.ndarray, k: float) -> None:
    edge = edge_for_radius(design.tiling, design.star_radius_px * k)
    cells = star_pattern(
        design.tiling, design.contact_angle, (0, 0, W, H), edge=edge, origin=origin
    )
    for c in cells:
        f_tile, f_star, f_ros = cell_colors(design.palette, c.rank)
        j = jitter_factor(c.tile.center / k)  # same colours at any resolution
        _poly(d, c.tile.vertices, fill=shade(f_tile, j))
        _poly(d, c.star.outline, fill=shade(f_star, j))
        if c.rosette is not None:
            _poly(d, c.rosette, fill=shade(f_ros, j))
    lead = hex_to_rgb(LEAD)
    for c in cells:
        _closed_line(d, c.tile.vertices, 0.05 * edge, lead)
        _closed_line(d, c.star.outline, 0.08 * edge, lead)
        if c.rosette is not None:
            _closed_line(d, c.rosette, 0.06 * edge, lead)


def _draw_girih(d, design: GlassDesign, W: int, H: int, origin: np.ndarray, k: float) -> None:
    """Grow a girih patch in unit-edge space covering the image, then draw it in pixels."""
    edge = design.star_radius_px * k / DECAGON_CIRCUMRADIUS
    ox, oy = origin
    region = box(-ox / edge, (oy - H) / edge, (W - ox) / edge, oy / edge)
    tiles = grow_patch(region, center=(0.0, 0.0))

    def px(pts) -> np.ndarray:
        p = np.asarray(pts, dtype=float)
        return np.column_stack([ox + p[:, 0] * edge, oy - p[:, 1] * edge])

    for t in tiles:
        j = jitter_factor(t.vertices.mean(axis=0) * 50)
        for r in tile_regions(t, design.contact_angle):
            color = girih_color(design.palette, r.tile_kind, r.ground)
            factor = 1.0 if r.ground else j
            _poly(d, px(np.asarray(r.polygon.exterior.coords)[:-1]), fill=shade(color, factor))
    lead = hex_to_rgb(LEAD)
    width = max(1, round(0.09 * edge))
    r = width / 2
    for t in tiles:
        for a, b in straps(t.vertices, design.contact_angle):
            ends = px([a, b])
            d.line([tuple(p) for p in ends], fill=lead, width=width)
            for p in ends:  # round caps, so meeting straps join cleanly
                d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=lead)


def pattern_origin(panel: GlassPanel) -> np.ndarray:
    """Where a panel's pattern is centred, in its pixels: the middle window's springline."""
    mid = panel.windows[len(panel.windows) // 2]
    return panel.to_px(np.array([[mid.center_x, mid.spring]]))[0]


def _window_mask(panel: GlassPanel, ss: int, size: tuple[int, int]) -> Image.Image:
    """255 inside the glazed arches, 0 elsewhere."""
    mask = Image.new("L", size, 0)
    md = ImageDraw.Draw(mask)
    for i, win in enumerate(panel.windows):
        if i not in panel.doors:  # an open doorway keeps its frame but has no glass
            _poly(md, panel.to_px(win.outline()) * ss, fill=255)
    return mask


def window_mask_and_frame(panel: GlassPanel) -> tuple[Image.Image, Image.Image, Image.Image]:
    """The panel's windows without their glass, at its size: where glass goes (white,
    opaque there and transparent elsewhere), the wooden frame (transparent elsewhere), and
    the frame with an open head. For a renderer drawing its own pattern into the windows
    (the drafting table, pl-aul.3): the pattern, cut to the first and covered by the second,
    is ``render_glass``'s; covered by the third instead, it fills the arch's head too, where
    the orosi's floral head was, as a window set at the table does (pl-0z9.4)."""
    size = panel.size_px
    k = panel.px_per_m / REFERENCE_PX_PER_M
    mask = Image.new("RGBA", size, (255, 255, 255, 0))
    mask.putalpha(_window_mask(panel, 1, size))
    frame = Image.new("RGBA", size, (0, 0, 0, 0))
    _draw_frame(frame, panel, 1, k)
    head = Image.new("RGBA", size, (0, 0, 0, 0))
    _draw_frame(head, panel, 1, k, open_head=True)
    return mask, frame, head


def _draw_penrose(d, design: GlassDesign, W: int, H: int, origin: np.ndarray, k: float) -> None:
    """Penrose rhombs and their Hankin straps (persia/penrose.py), coloured as girih's are:
    the ground along the edges one colour, each rhomb's enclosed pieces by its kind."""
    edge = design.star_radius_px * k
    ox, oy = origin
    hw = max(ox, W - ox) / edge
    hh = max(oy, H - oy) / edge
    tiles = penrose.patch(hw, hh)

    def px(pts) -> np.ndarray:
        p = np.asarray(pts, dtype=float)
        return np.column_stack([ox + p[:, 0] * edge, oy - p[:, 1] * edge])

    colors = PALETTES[design.palette]
    for t in tiles:
        j = jitter_factor(t.vertices.mean(axis=0) * 50)
        for r in penrose.regions(t, design.contact_angle):
            color = colors[penrose.SLOTS["ground" if r.ground else t.kind]]
            _poly(
                d,
                px(np.asarray(r.polygon.exterior.coords)[:-1]),
                fill=shade(color, 1.0 if r.ground else j),
            )
    lead = hex_to_rgb(LEAD)
    width = max(1, round(0.09 * edge))
    rr = width / 2
    for t in tiles:
        for a, b in straps(t.vertices, design.contact_angle):
            ends = px([a, b])
            d.line([tuple(p) for p in ends], fill=lead, width=width)
            for p in ends:
                d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=lead)


def _draw_darb_i_imam(d, design: GlassDesign, W: int, H: int, origin: np.ndarray, k: float) -> None:
    """Girih within girih, as at the Darb-i Imam: the small tiles coloured and leaded as girih
    is, and over them the large tiles' straps as wide bands (on the shrine, the large pattern
    reads as raised lines across the small one)."""
    edge = design.star_radius_px * k / DECAGON_CIRCUMRADIUS  # the small tiles' edge, px
    ox, oy = origin
    big, small = girih_subdivision.darb_i_imam(
        (-ox / edge, (oy - H) / edge, (W - ox) / edge, oy / edge)
    )

    def px(pts) -> np.ndarray:
        p = np.asarray(pts, dtype=float)
        return np.column_stack([ox + p[:, 0] * edge, oy - p[:, 1] * edge])

    for t in small:
        j = jitter_factor(t.vertices.mean(axis=0) * 50 / girih_subdivision.RATIO)
        for r in tile_regions(t, design.contact_angle):
            color = girih_color(design.palette, r.tile_kind, r.ground)
            _poly(
                d,
                px(np.asarray(r.polygon.exterior.coords)[:-1]),
                fill=shade(color, 1.0 if r.ground else j),
            )
    lead = hex_to_rgb(LEAD)
    width = max(1, round(0.09 * edge))
    for t in small:
        for a, b in straps(t.vertices, design.contact_angle):
            d.line([tuple(p) for p in px([a, b])], fill=lead, width=width)
    band = hex_to_rgb(PALETTES[design.palette][3])
    wide = max(2, round(0.45 * edge))
    for t in big:
        for a, b in straps(t.vertices, design.contact_angle):
            ends = px([a, b])
            d.line([tuple(p) for p in ends], fill=lead, width=wide + 2 * width)
    for t in big:
        for a, b in straps(t.vertices, design.contact_angle):
            ends = px([a, b])
            d.line([tuple(p) for p in ends], fill=band, width=wide)
            for p in ends:
                r = wide / 2
                d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=band)


def _mask_and_frame(
    img: Image.Image, panel: GlassPanel, ss: int, k: float, palette: str = "Shiraz"
) -> None:
    # Transparent outside the arches.
    img.putalpha(ImageChops.multiply(img.getchannel("A"), _window_mask(panel, ss, img.size)))
    _draw_frame(img, panel, ss, k, palette)


def _draw_frame(
    img: Image.Image,
    panel: GlassPanel,
    ss: int,
    k: float,
    palette: str = "Shiraz",
    *,
    open_head: bool = False,
) -> None:
    """The wooden frame round each arch, and its transom at the springline; in an orosi
    panel, the glazed windows' carpentry inside it (`_draw_orosi`), its head left open
    with `open_head`."""
    outlines = [panel.to_px(win.outline()) * ss for win in panel.windows]
    if panel.frame == "orosi":
        for i, win in enumerate(panel.windows):
            if i not in panel.doors:  # an open doorway: its sashes are raised out of sight
                _draw_orosi(img, panel, win, ss, palette, open_head=open_head)
    fd = ImageDraw.Draw(img)
    wood = (*hex_to_rgb(WOOD), 255)
    for win, o in zip(panel.windows, outlines, strict=True):
        _closed_line(fd, o, 16 * k, wood)
        y = panel.to_px(np.array([[0.0, win.spring]]))[0, 1] * ss
        xa = panel.to_px(np.array([[win.center_x - win.width / 2, 0.0]]))[0, 0] * ss
        xb = panel.to_px(np.array([[win.center_x + win.width / 2, 0.0]]))[0, 0] * ss
        fd.line([(xa, y), (xb, y)], fill=wood, width=round(9 * k))


def _floral_head(width: int, height: int, palette: str) -> Image.Image:
    """Stagger twelve-petal flowers between the posts, with stars in the gaps."""
    blue, red, _, green, _, ivory = PALETTES[palette]
    if palette == "Shiraz":
        # Brighter flashed glass in the fixed head, after the winter hall photograph.
        blue, red, green, ivory = "#145be3", "#ed1644", "#0aca91", "#fff7d9"
    image = Image.new("RGBA", (width, height), red)
    draw = ImageDraw.Draw(image)
    bar = max(1, round(width * 0.005))
    # One horizontal step reaches the next post. Four half-rows bring the
    # upper flower just under the apex. Draw beyond the sides for the arch mask.
    dx, dy = width / 4, height * 0.276

    def pane(points: list[tuple[float, float]], colour: str) -> None:
        draw.polygon(points, fill=colour)
        draw.line([*points, points[0]], fill=WOOD, width=bar, joint="curve")

    for col in range(-2, 3):
        x = width / 2 + col * dx
        for row in range((col + 1) % 2, 5, 2):
            y = height - row * dy
            centre = (x, y)
            main = col == 0 and row == 1
            inner, outer = (blue, green) if main else (red, blue)
            if abs(col) == 2:
                outer = green

            # Each petal shares its bevelled tip with two pieces of the collar.
            def point(step: int, radius: float, x=x, y=y) -> tuple[float, float]:
                angle = np.pi * step / 12
                return (x + dx * 0.58 * radius * np.cos(angle), y + dy * radius * np.sin(angle))

            for i in range(0, 24, 2):
                a, tip, b = point(i, 0.48), point(i + 1, 0.61), point(i + 2, 0.48)
                u, v, w = point(i, 0.92), point(i + 1, 0.93), point(i + 2, 0.92)
                pane([centre, a, tip, b], inner)
                pane([a, u, v, tip], outer)
                pane([tip, v, w, b], outer)
            pane([point(i, 0.105) for i in range(0, 24, 2)], WOOD)

    # Six-point stars sit at the centroids of adjacent triples of flowers.
    for col in range(-2, 2):
        for row in range(4):
            offset = 1 / 3 if (col + row) % 2 == 0 else 2 / 3
            x = width / 2 + (col + offset) * dx
            y = height - row * dy
            points = []
            for i in range(12):
                angle = np.pi * i / 6
                r = 0.32 if i % 2 == 0 else 0.19
                points.append((x + dx * 0.58 * r * np.cos(angle), y + dy * r * np.sin(angle)))
            pane(points, ivory)
            for i in range(1, 12, 2):
                draw.line([(x, y), points[i]], fill=WOOD, width=bar)
    return image


def _draw_orosi(
    img: Image.Image, panel: GlassPanel, win, ss: int, palette: str, *, open_head: bool = False
) -> None:
    """An orosi's carpentry over a window's glass, as at Nasir al-Mulk's winter hall (the
    owner's photo; the parts as Destination Iran's "Orosi-Sazi Art" names them): the fixed
    arched head over the transom a field of rosettes and stars; under
    the transom three lights over four tall leaves with solid foot panels.
    With ``open_head`` the drawing fills the whole head, the posts stopping at the transom.
    The layer is cut to the window, so nothing spills past the arch; dark wood, as the frame is."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    wood = (*hex_to_rgb(WOOD), 255)
    colours = PALETTES[palette]
    m = panel.px_per_m * ss  # canvas px per metre

    def P(x: float, y: float) -> tuple[float, float]:
        p = panel.to_px(np.array([[x, y]]))[0] * ss
        return float(p[0]), float(p[1])

    def rect(x0: float, y0: float, x1: float, y1: float, fill) -> None:
        a, b = P(x0, y1), P(x1, y0)
        d.rectangle([a, b], fill=fill)

    def glass(c: str, x: float, y: float) -> tuple[int, int, int, int]:
        return (*shade(c, jitter_factor((x * 7.3, y * 5.1))), 255)

    cx, w, s, b = win.center_x, win.width, win.spring, win.bottom
    left, right = cx - w / 2, cx + w / 2

    if not open_head:
        head = _floral_head(round(w * m), round((win.apex - s) * m), palette)
        layer.paste(head, tuple(round(v) for v in P(left, win.apex)))

    # Two quarter-width posts carry through the transom into the fixed head; a head set at the
    # table is all the player's, the posts stopping at the transom (pl-0z9.4: its light reaches
    # the niche uncut; owner, 12 Dec 2026).
    # The middle joint stops at the rail so the central light spans two leaves.
    pitch = w / 4
    band_top, band_bottom = s - 0.045, s - 0.45
    rail = s - RAIL_DROP
    rect(left, band_top, right, s + 0.045, wood)
    rect(left, rail, right, band_bottom, wood)
    for x in (cx - pitch, cx + pitch):
        rect(x - 0.055, rail, x + 0.055, s if open_head else win.apex, wood)

    # Three lights, each with its own clipped lattice of small coloured panes.
    for start, count in ((0, 1), (1, 2), (3, 1)):
        x0 = left + start * pitch + 0.055
        x1 = left + (start + count) * pitch - 0.055
        dx, dy = (x1 - x0) / (4 * count), (band_top - band_bottom) / 2
        for i in range(8 * count + 1):
            for j in range(i % 2, 5, 2):
                x, y = x0 + i * dx / 2, band_bottom + j * dy / 2
                points = [
                    P(max(x0, x - dx / 2), y),
                    P(x, min(band_top, y + dy / 2)),
                    P(min(x1, x + dx / 2), y),
                    P(x, max(band_bottom, y - dy / 2)),
                ]
                c = colours[((i + j) // 2) % 4]
                d.polygon(points, fill=glass(c, x, y))
                d.line([*points, points[0]], fill=wood, width=max(1, round(0.012 * m)))

    # Four continuous panes above recessed wooden foot panels. Paint only
    # the carpentry here so a drawing remains visible along the entire leaf.
    sill = b + FOOT
    rect(left, b, right, sill, wood)
    for i in range(4):
        x0 = left + i * pitch
        x1 = x0 + pitch
        rect(x0, sill, x0 + STILE, rail, wood)
        rect(x1 - STILE, sill, x1, rail, wood)
        for inset, tone in ((0.07, 0.62), (0.085, 1.32), (0.1, 0.88)):
            rect(x0 + inset, b + inset, x1 - inset, sill - inset, (*shade(WOOD, tone), 255))
        if i:
            rect(x0 - 0.009, b, x0 + 0.009, rail, (*shade(WOOD, 0.55), 255))

    # Cut to this window, then lay over the glass.
    cut = Image.new("L", img.size, 0)
    ImageDraw.Draw(cut).polygon([tuple(p) for p in panel.to_px(win.outline()) * ss], fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), cut))
    img.alpha_composite(layer)
