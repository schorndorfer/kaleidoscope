"""Persian carpets: lachak-toranj designs rendered as textures.

*Lachak-toranj* ("corners and medallion") is the classic layout of Kashan, Isfahan and
Tabriz carpets: a lobed central medallion (toranj), quarter medallions in the four corners
of the field (lachak), and a main border between narrow guard stripes. The medallion here
is an eight-fold Hankin star, the same geometry as the glass, so carpet and window share
one grammar.

Hand-knotted carpets show *abrash*: faint bands of colour across the carpet where each
batch of hand-dyed wool came out slightly different. It's added along the carpet's length.

Carpet coordinates are metres with the origin at a corner, x across the width and y along
the length; the image has x to the right and y down.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from persian_light.core.geometry import regular_polygon
from persian_light.persia import motifs
from persian_light.persia.hankin import hankin
from persian_light.persia.palettes import hex_to_rgb


@dataclass(frozen=True)
class CarpetPalette:
    field: str
    border: str
    guard: str
    medallion: str
    star: str
    accent: str
    outline: str


CARPET_PALETTES: dict[str, CarpetPalette] = {
    # madder field, indigo border, ivory medallion
    "kashan": CarpetPalette(
        "#9e2a2b", "#1f2f5c", "#d9a43b", "#e9dcc0", "#24366b", "#3e6b4a", "#2a1a14"
    ),
    # ivory field, madder border, indigo medallion
    "isfahan": CarpetPalette(
        "#e6d6b5", "#8c2431", "#c7922f", "#24366b", "#a8323a", "#3e6b4a", "#2a1a14"
    ),
    # indigo field, madder border, madder medallion
    "tabriz": CarpetPalette(
        "#22345f", "#8f2b2e", "#e6d6b5", "#8f2b2e", "#e6d6b5", "#c7922f", "#14101c"
    ),
}


@dataclass(frozen=True)
class CarpetDesign:
    palette: str
    width: float  # metres
    length: float
    px_per_m: int = 256
    abrash: float = 0.05  # strength of the colour banding; 0 for none
    field: str = "herati"  # the field's pattern: "herati", or "stars" (the first version's)
    herati_unit: float = 0.26  # metres between herati centres

    @property
    def size_px(self) -> tuple[int, int]:
        return round(self.width * self.px_per_m), round(self.length * self.px_per_m)


GUARD = 0.05  # outer and inner guard stripes, metres
BORDER = 0.26  # main border


def lobed(
    center: tuple[float, float], rx: float, ry: float, lobes: int = 16, n: int = 256
) -> np.ndarray:
    """A scalloped ellipse, the outline of a medallion."""
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    r = 1 + 0.08 * np.cos(lobes * t)
    return np.column_stack([center[0] + rx * r * np.cos(t), center[1] + ry * r * np.sin(t)])


def star8(center: tuple[float, float], radius: float, angle: float = 67.0) -> np.ndarray:
    """An eight-pointed Hankin star in a regular octagon."""
    octagon = regular_polygon(center, 8, radius, math.pi / 8)
    return hankin(octagon, angle).outline


def render_carpet(design: CarpetDesign, supersample: int = 2) -> Image.Image:
    p = CARPET_PALETTES[design.palette]
    w, h = design.size_px
    s = design.px_per_m * supersample
    img = Image.new("RGB", (w * supersample, h * supersample), p.guard)
    draw = ImageDraw.Draw(img)

    def px(pts: np.ndarray) -> list[tuple[float, float]]:
        return [(float(x) * s, float(y) * s) for x, y in pts]

    def rect(x0: float, y0: float, x1: float, y1: float, color: str) -> None:
        # Pillow's rectangles include their end pixel; stop one short so they mirror cleanly.
        draw.rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], fill=color)

    W, L = design.width, design.length
    # Guards and border, from the outside in.
    b0 = GUARD
    b1 = b0 + BORDER
    f0 = b1 + GUARD  # where the field starts
    rect(b0, b0, W - b0, L - b0, p.border)
    rect(b1, b1, W - b1, L - b1, p.guard)
    rect(f0, f0, W - f0, L - f0, p.field)

    # Border motif: stars along the border's centre line, evenly spaced on each side,
    # alternating colours counted from the nearer end (so the carpet stays mirror-
    # symmetric), with a small diamond between neighbours.
    mid = b0 + BORDER / 2
    for (ax, ay), (bx, by) in (
        ((mid, mid), (W - mid, mid)),
        ((mid, L - mid), (W - mid, L - mid)),
        ((mid, mid), (mid, L - mid)),
        ((W - mid, mid), (W - mid, L - mid)),
    ):
        length = math.hypot(bx - ax, by - ay)
        count = max(2, round(length / 0.34))
        for k in range(count + 1):
            t = k / count
            c = (ax + t * (bx - ax), ay + t * (by - ay))
            draw.polygon(
                px(star8(c, BORDER * 0.36)), fill=p.medallion if min(k, count - k) % 2 else p.accent
            )
            if k < count:
                t2 = (k + 0.5) / count
                d = (ax + t2 * (bx - ax), ay + t2 * (by - ay))
                draw.polygon(px(regular_polygon(d, 4, BORDER * 0.14)), fill=p.guard)

    fw, fl = W - 2 * f0, L - 2 * f0
    if design.field == "herati":
        _herati_field(img, design, p, (f0, f0, W - f0, L - f0), s)
    else:
        _star_field(draw, p, f0, fw, fl, px)
    _corners_and_medallion(img, draw, design, p, f0, fw, fl, s, px)

    img = img.resize((w, h), Image.Resampling.LANCZOS)
    if design.abrash > 0:
        img = _abrash(img, design)
    return img


def _star_field(draw, p: CarpetPalette, f0: float, fw: float, fl: float, px) -> None:
    """The first version's field: a quiet lattice of small four-pointed stars."""
    step = 0.3
    nx, ny = max(1, round(fw / step)), max(1, round(fl / step))
    for i in range(nx):
        for j in range(ny):
            c = (f0 + (i + 0.5) * fw / nx, f0 + (j + 0.5) * fl / ny)
            square = regular_polygon(c, 4, step * 0.28, math.pi / 4)
            draw.polygon(
                px(hankin(square, 50).outline),
                fill=p.accent if (min(i, nx - 1 - i) + min(j, ny - 1 - j)) % 2 else p.guard,
            )


def herati_unit(centre: tuple[float, float], u: float) -> list[motifs.Shape]:
    """One herati: a rosette in a diamond whose points lie u/2 from the centre, four long
    leaves toward the diamond's sides, and the diamond's sides as thin stems."""
    cx, cy = centre
    shapes = motifs.rosette(centre, u * 0.16, petals=8, heart=0.4)
    points = [(cx + u / 2, cy), (cx, cy + u / 2), (cx - u / 2, cy), (cx, cy - u / 2)]
    for k in range(4):
        a, b = np.asarray(points[k]), np.asarray(points[(k + 1) % 4])
        mid = (a + b) / 2
        inward = (np.asarray(centre) - mid) * 0.12
        stem = motifs.bezier(
            tuple(a),
            tuple(a + (b - a) * 0.33 + inward),
            tuple(a + (b - a) * 0.66 + inward),
            tuple(b),
            24,
        )
        shapes.append(motifs.Shape(motifs.thicken(stem, u * 0.022, u * 0.022), "stem"))
        # A leaf toward this side's middle (on the diagonal), so the unit is mirror-symmetric
        # both ways (a carpet is woven mirrored from its centre lines).
        c = np.asarray(centre)
        shapes.append(motifs.leaf(tuple(c + (mid - c) * 0.3), tuple(c + (mid - c) * 0.9), u * 0.09))
    return shapes


def _herati_field(img: Image.Image, design: CarpetDesign, p: CarpetPalette, box, s: float) -> None:
    """The field as a herati lattice centred on the carpet: diamonds round rosettes, small
    palmettes where neighbouring diamonds meet, rosettes in the gaps; clipped to the field."""
    x0, y0, x1, y1 = box
    u = design.herati_unit
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    nx, ny = math.ceil((x1 - x0) / u / 2) + 1, math.ceil((y1 - y0) / u / 2) + 1
    layer = img.copy()
    draw = ImageDraw.Draw(layer)
    colours = {
        "petal": p.medallion,
        "heart": p.star,
        "stem": p.accent,
        "leaf": p.accent,
        "body": p.border,
        "inner": p.medallion,
        "crown": p.medallion,
    }

    def fill(shapes: list[motifs.Shape]) -> None:
        for sh in shapes:
            pts = [(x * s, y * s) for x, y in sh.polygon.exterior.coords]
            draw.polygon(pts, fill=colours.get(sh.role, p.accent), outline=p.outline)

    for i in range(-nx, nx + 1):
        for j in range(-ny, ny + 1):
            c = (cx + i * u, cy + j * u)
            fill(herati_unit(c, u))
            # Where this diamond meets its right and lower neighbours: a palmette each, and a
            # small rosette in the gap between four diamonds.
            # Each palmette points away from the carpet's centre lines, keeping the mirror.
            right, below = (c[0] + u / 2, c[1]), (c[0], c[1] + u / 2)
            fill(
                motifs.palmette(
                    right, u * 0.24, lobes=5, turn=-math.pi / 2 if right[0] > cx else math.pi / 2
                )
            )
            fill(motifs.palmette(below, u * 0.24, lobes=5, turn=0.0 if below[1] > cy else math.pi))
            fill(motifs.rosette((c[0] + u / 2, c[1] + u / 2), u * 0.09, petals=6))
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rectangle([x0 * s, y0 * s, x1 * s, y1 * s], fill=255)
    img.paste(layer, mask=mask)


def _corners_and_medallion(
    img, draw, design: CarpetDesign, p: CarpetPalette, f0, fw, fl, s, px
) -> None:
    W, L = design.width, design.length
    # Corner quarter-medallions (lachak), clipped to the field by drawing them on a layer.
    cx, cy = W / 2, L / 2
    corner = Image.new("L", img.size, 0)
    cdraw = ImageDraw.Draw(corner)
    rx, ry = fw * 0.18, fl * 0.18
    corners = ((f0, f0), (W - f0, f0), (f0, L - f0), (W - f0, L - f0))
    for x, y in corners:
        cdraw.polygon(px(lobed((x, y), rx * 1.06, ry * 1.06)), fill=128)  # outline ring
        cdraw.polygon(px(lobed((x, y), rx, ry)), fill=255)
    field_mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(field_mask).rectangle([f0 * s, f0 * s, (W - f0) * s, (L - f0) * s], fill=255)
    clipped = np.minimum(np.asarray(corner), np.asarray(field_mask))
    img.paste(p.outline, mask=Image.fromarray(((clipped == 128) * 255).astype(np.uint8)))
    img.paste(p.border, mask=Image.fromarray(((clipped == 255) * 255).astype(np.uint8)))

    # Central medallion (toranj): lobed outline, an eight-fold star, a rosette at its heart.
    mr = min(fw, fl) * 0.30
    draw.polygon(px(lobed((cx, cy), mr * 1.12, mr * 1.12 * fl / fw)), fill=p.outline)
    draw.polygon(px(lobed((cx, cy), mr * 1.06, mr * 1.06 * fl / fw)), fill=p.medallion)
    draw.polygon(px(star8((cx, cy), mr * 0.86)), fill=p.star)
    draw.polygon(px(star8((cx, cy), mr * 0.42, 60)), fill=p.guard)
    draw.polygon(px(regular_polygon((cx, cy), 8, mr * 0.14, math.pi / 8)), fill=p.field)


def _abrash(img: Image.Image, design: CarpetDesign) -> Image.Image:
    """Faint bands across the carpet (along y), from a smooth, deterministic wobble."""
    a = np.asarray(img).astype(np.float64)
    y = np.linspace(0, design.length, a.shape[0])
    seed = sum(map(ord, design.palette))
    wobble = (
        np.sin(2 * math.pi * (y / 0.9 + seed * 0.13))
        + 0.6 * np.sin(2 * math.pi * (y / 0.37 + seed * 0.29))
    ) / 1.6
    a *= (1 + design.abrash * wobble)[:, None, None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def palette_rgb(name: str) -> dict[str, tuple[int, int, int]]:
    """Palette colours as RGB, for tests and tools."""
    p = CARPET_PALETTES[name]
    return {k: hex_to_rgb(getattr(p, k)) for k in p.__dataclass_fields__}
