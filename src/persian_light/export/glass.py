"""Stained-glass textures: a star pattern masked to arch windows, with lead and a wood frame.

The PNG is transparent outside the windows. Renderers use it both to draw the glass and
to colour the sunlight that passes through it.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from persian_light.palettes import LEAD, WOOD, cell_colors, hex_to_rgb, jitter_factor, shade
from persian_light.pattern import edge_for_radius, star_pattern
from persian_light.windows import GlassPanel


@dataclass(frozen=True)
class GlassDesign:
    tiling: str
    contact_angle: float
    palette: str
    star_radius_px: float = 34.0  # circumradius of the tiling's largest polygon, in pixels


def _poly(draw: ImageDraw.ImageDraw, pts: np.ndarray, **kw) -> None:
    draw.polygon([tuple(p) for p in pts], **kw)


def _closed_line(draw: ImageDraw.ImageDraw, pts: np.ndarray, width: float, fill) -> None:
    seq = [tuple(p) for p in pts] + [tuple(pts[0])]
    draw.line(seq, fill=fill, width=max(1, round(width)), joint="curve")


def render_glass(panel: GlassPanel, design: GlassDesign, *, supersample: int = 2) -> Image.Image:
    """Render the glass for ``panel`` as an RGBA image of ``panel.size_px``."""
    ss = supersample
    w, h = panel.size_px
    W, H = w * ss, h * ss

    # Pattern lives in pixel space, centred on the middle window's springline.
    mid = panel.windows[len(panel.windows) // 2]
    origin = panel.to_px(np.array([[mid.center_x, mid.spring]]))[0] * ss
    edge = edge_for_radius(design.tiling, design.star_radius_px * ss)
    cells = star_pattern(
        design.tiling, design.contact_angle, (0, 0, W, H), edge=edge, origin=origin
    )

    img = Image.new("RGBA", (W, H), (*hex_to_rgb(LEAD), 255))
    d = ImageDraw.Draw(img)
    for c in cells:
        f_tile, f_star, f_ros = cell_colors(design.palette, c.rank)
        j = jitter_factor(c.tile.center / ss)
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

    # Transparent outside the arches.
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    outlines = [panel.to_px(win.outline()) * ss for win in panel.windows]
    for o in outlines:
        _poly(md, o, fill=255)
    img.putalpha(ImageChops.multiply(img.getchannel("A"), mask))

    # Wooden frame and transom at the springline.
    fd = ImageDraw.Draw(img)
    wood = (*hex_to_rgb(WOOD), 255)
    for win, o in zip(panel.windows, outlines, strict=True):
        _closed_line(fd, o, 16 * ss, wood)
        y = panel.to_px(np.array([[0.0, win.spring]]))[0, 1] * ss
        xa = panel.to_px(np.array([[win.center_x - win.width / 2, 0.0]]))[0, 0] * ss
        xb = panel.to_px(np.array([[win.center_x + win.width / 2, 0.0]]))[0, 0] * ss
        fd.line([(xa, y), (xb, y)], fill=wood, width=9 * ss)

    return img.resize((w, h), Image.Resampling.LANCZOS) if ss > 1 else img
