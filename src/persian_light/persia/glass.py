"""Stained-glass textures: a star pattern masked to arch windows, with lead and a wood frame.

The PNG is transparent outside the windows. Renderers use it both to draw the glass and
to colour the sunlight that passes through it.
"""

from __future__ import annotations

from dataclasses import dataclass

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


def render_glass(panel: GlassPanel, design: GlassDesign, *, supersample: int = 2) -> Image.Image:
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
    the orosi's sunburst was, as a window set at the table does (pl-0z9.4)."""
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


def _draw_orosi(
    img: Image.Image, panel: GlassPanel, win, ss: int, palette: str, *, open_head: bool = False
) -> None:
    """An orosi's carpentry over a window's glass, as at Nasir al-Mulk's winter hall (the
    owner's photo; the parts as Destination Iran's "Orosi-Sazi Art" names them): the fixed
    arched head over the transom a sunburst of coloured rings split by radiating bars; under
    the transom a band of small rectangular panes; below, down to the sill, three sash leaves
    between mullions, each two columns of stacked panes with a medallion at each pane's heart.
    The pattern (the design's glass) shows round the medallions, and with `open_head` fills
    the head where the sunburst was (a window set at the table). Drawn on its own layer and
    cut to the window, so nothing spills past the arch; dark wood, as the frame is."""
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

    # The head: a sunburst about the transom's middle, rings outward, each ring's pieces in
    # two colours by turns, then the wood: the rings' arcs and the radiating bars.
    # (Left open for a window set at the table: its pattern fills the head.)
    if not open_head:
        C = P(cx, s)
        radii = (0.24, 0.58, 0.95, 1.38, 2.2)
        spokes = (6, 12, 16, 24, 32)
        ring_colours = ((2, 5), (1, 0), (3, 2), (0, 4), (1, 3))
        for i in reversed(range(len(radii))):
            r = radii[i] * m
            n = spokes[i]
            for j in range(n):
                a0, a1 = 180 + 180 * j / n, 180 + 180 * (j + 1) / n
                c = colours[ring_colours[i][j % 2] % len(colours)]
                d.pieslice([C[0] - r, C[1] - r, C[0] + r, C[1] + r], a0, a1, fill=glass(c, i, j))
        bar = 0.022 * m
        for i, rr in enumerate(radii):
            r = rr * m
            d.arc([C[0] - r, C[1] - r, C[0] + r, C[1] + r], 180, 360, fill=wood, width=round(bar))
            inner = (radii[i - 1] if i else 0.0) * m
            for j in range(spokes[i] + 1):
                t = np.pi * j / spokes[i]
                u = (-np.cos(t), -np.sin(t))
                a, z = (
                    (C[0] + inner * u[0], C[1] + inner * u[1]),
                    (C[0] + r * u[0], C[1] + r * u[1]),
                )
                d.line([a, z], fill=wood, width=round(bar))

    # The transom (kolah), and under it the band of small panes on its rail.
    band_top, band_bottom = s - 0.045, s - 0.045 - 0.26
    rect(left, s - 0.045, right, s + 0.045, wood)
    n_band = 10
    pw = w / n_band
    for j in range(n_band):
        x0 = left + j * pw
        c = colours[(1, 2, 0, 3)[j % 4] % len(colours)]
        rect(x0, band_bottom, x0 + pw, band_top, glass(c, x0, s))
        rect(x0 - 0.012, band_bottom, x0 + 0.012, band_top, wood)
    rail = band_bottom - 0.05
    rect(left, rail, right, band_bottom, wood)

    # The sashes: three leaves between mullions, over the sill.
    sill = b + 0.12
    rect(left, b - 0.05, right, sill, wood)
    leaves, mullion, stile, rows = 3, 0.06, 0.035, 5
    inner = (right - left - (leaves - 1) * mullion) / leaves
    for L in range(leaves):
        lx0 = left + L * (inner + mullion)
        lx1 = lx0 + inner
        if L:
            rect(lx0 - mullion, sill, lx0, rail, wood)
        cols = (lx0 + stile, (lx0 + lx1) / 2, lx1 - stile)
        ph = (rail - sill - 2 * stile) / rows
        # The leaf's own frame and middle bar, and the rails between its panes.
        rect(lx0, sill, lx0 + stile, rail, wood)
        rect(lx1 - stile, sill, lx1, rail, wood)
        rect(cols[1] - 0.015, sill, cols[1] + 0.015, rail, wood)
        for k_ in range(rows + 1):
            y = sill + stile + k_ * ph
            rect(lx0, y - 0.015, lx1, y + 0.015, wood)
        # A medallion at each pane's heart: a wood ring round a coloured disc and its eye.
        for half in range(2):
            mx = (cols[half] + cols[half + 1]) / 2
            for k_ in range(rows):
                my = sill + stile + (k_ + 0.5) * ph
                X, Y = P(mx, my)
                for rad, c in ((0.115, None), (0.095, (1, 0)[k_ % 2]), (0.04, 2)):
                    R = rad * m
                    fill = wood if c is None else glass(colours[c % len(colours)], mx, my)
                    d.ellipse([X - R, Y - R, X + R, Y + R], fill=fill)
                R = 0.04 * m
                d.ellipse([X - R, Y - R, X + R, Y + R], outline=wood, width=round(0.012 * m))

    # Cut to this window, then lay over the glass.
    cut = Image.new("L", img.size, 0)
    ImageDraw.Draw(cut).polygon([tuple(p) for p in panel.to_px(win.outline()) * ss], fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), cut))
    img.alpha_composite(layer)
