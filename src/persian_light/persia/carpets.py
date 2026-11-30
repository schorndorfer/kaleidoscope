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
    px_per_m: int = 320
    abrash: float = 0.05  # strength of the colour banding; 0 for none
    field: str = "herati"  # the field's pattern: "herati", or "stars" (the first version's)
    herati_unit: float = 0.26  # metres between herati centres
    border: str = "floral"  # "floral" (a vine with palmettes and rosettes) or "stars"
    medallion: str = "floral"  # "floral" (palmettes, arabesques, pendants) or "star" (the glass's)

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
        # Rounded to whole pixels first, so a band inset by a fractional pixel mirrors
        # exactly (Pillow truncates, which would shift one side by a pixel).
        box = [round(x0 * s), round(y0 * s), round(x1 * s) - 1, round(y1 * s) - 1]
        draw.rectangle(box, fill=color)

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
    if design.border == "floral":
        _floral_border(img, design, p, s)
    for (ax, ay), (bx, by) in (
        ()
        if design.border == "floral"
        else (
            ((mid, mid), (W - mid, mid)),
            ((mid, L - mid), (W - mid, L - mid)),
            ((mid, mid), (mid, L - mid)),
            ((W - mid, mid), (W - mid, L - mid)),
        )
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
    if design.medallion == "floral":
        _floral_corners_and_medallion(img, design, p, f0, fw, fl, s)
    else:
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


BORDER_SPACING = 0.2  # metres between the main border's motifs, about


def _sides(W: float, L: float, inset: float):
    """The four sides of the rectangle ``inset`` in from the carpet's edge, as (start,
    end, inward normal), each running from corner to corner."""
    a, b, c, d = (inset, inset), (W - inset, inset), (inset, L - inset), (W - inset, L - inset)
    return ((a, b, (0, 1)), (c, d, (0, -1)), (a, c, (1, 0)), (b, d, (-1, 0)))


def _floral_border(img: Image.Image, design: CarpetDesign, p: CarpetPalette, s: float) -> None:
    """The main border: along each side a vine meanders between a row of motifs (palmettes
    pointing into the field alternating with rosettes), passing alternately inside and
    outside them, with a larger rosette in each corner where two sides' vines meet; and the
    guard stripes either side as chains of small rosettes between thin rules. Each side has
    an odd number of motifs and its vine is drawn from both corners toward the middle, so the
    carpet keeps both mirrors."""
    draw = ImageDraw.Draw(img)
    W, L = design.width, design.length
    mid = GUARD + BORDER / 2
    amp = BORDER * 0.26
    palm = {
        "petal": p.medallion,
        "body": p.field,
        "inner": p.guard,
        "crown": p.guard,
        "heart": p.guard,
        "leaf": p.accent,
    }
    rose = {"petal": p.field, "heart": p.guard}
    for start, end, normal in _sides(W, L, mid):
        a, b, n = np.asarray(start), np.asarray(end), np.asarray(normal, dtype=float)
        length = float(np.linalg.norm(b - a))
        u = (b - a) / length
        count = max(1, 2 * round((length / BORDER_SPACING - 1) / 2) + 1)  # odd
        step = length / (count + 1)
        # The vine: a sine through the motif positions' gaps, crest (inward or outward) at
        # each motif; drawn as two halves from the corners to the middle.
        for from_a in (True, False):
            t = np.linspace(0, length / 2, 200)
            wave = amp * np.sin(np.pi * t / step)
            travel = u if from_a else -u
            pts = (a if from_a else b) + np.outer(t, travel) + np.outer(wave, n)
            # Leaves start on the inward side whichever way the half runs, so each half is
            # the other's mirror image (a mirror swaps left and right of travel).
            first = 1 if np.dot((-travel[1], travel[0]), n) > 0 else -1
            leafy = motifs.vine(
                pts, BORDER * 0.045, step * 0.5, BORDER * 0.16, buds=False, first_side=first
            )
            _fill(draw, leafy, {"stem": p.guard, "leaf": p.accent}, p.outline, s)
        for k in range(1, count + 1):
            c = a + u * step * k
            if k % 2:
                turn = math.atan2(n[1], n[0]) - math.pi / 2  # pointing into the field
                base = c - n * BORDER * 0.22
                _fill(
                    draw,
                    motifs.palmette(tuple(base), BORDER * 0.48, lobes=5, turn=turn),
                    palm,
                    p.outline,
                    s,
                )
            else:
                _fill(
                    draw,
                    motifs.rosette(tuple(c), BORDER * 0.22, petals=8, heart=0.35),
                    rose,
                    p.outline,
                    s,
                )
    for x, y in ((mid, mid), (W - mid, mid), (mid, L - mid), (W - mid, L - mid)):
        _fill(
            draw,
            motifs.rosette((x, y), BORDER * 0.36, petals=12, heart=0.3),
            {"petal": p.medallion, "heart": p.field},
            p.outline,
            s,
        )
        _fill(draw, motifs.rosette((x, y), BORDER * 0.14, petals=8, heart=0.4), rose, p.outline, s)

    # Guard stripes: thin rules at their edges and a chain of small rosettes along each.
    for inset in (0.0, GUARD, GUARD + BORDER, 2 * GUARD + BORDER):
        r = max(1, round(0.006 * s))
        x0, y0 = round(inset * s), round(inset * s)
        x1, y1 = round((W - inset) * s) - 1, round((L - inset) * s) - 1
        draw.rectangle([x0, y0, x1, y1], outline=p.outline, width=r)
    for inset in (GUARD / 2, GUARD * 1.5 + BORDER):
        for start, end, _ in _sides(W, L, inset):
            a, b = np.asarray(start), np.asarray(end)
            length = float(np.linalg.norm(b - a))
            count = max(1, round(length / (GUARD * 1.2)))
            for k in range(count + 1):
                c = a + (b - a) * k / count
                colour = p.field if min(k, count - k) % 2 else p.border
                _fill(
                    draw,
                    motifs.rosette(tuple(c), GUARD * 0.36, petals=4, heart=0.4, turn=math.pi / 4),
                    {"petal": colour, "heart": p.medallion},
                    p.outline,
                    s,
                )


def scalloped(
    center: tuple[float, float], rx: float, ry: float, scallops: int = 24, n: int = 480
) -> np.ndarray:
    """An ellipse whose rim is a ring of rounded scallops meeting in points: the outline of a
    medallion. ``scallops`` a multiple of 4 keeps it mirror-symmetric both ways."""
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    r = 0.9 + 0.1 * np.abs(np.sin(scallops / 2 * t))
    return np.column_stack([center[0] + rx * r * np.cos(t), center[1] + ry * r * np.sin(t)])


def _fill(
    draw: ImageDraw.ImageDraw, shapes, colours: dict[str, str], outline: str, s: float
) -> None:
    for sh in shapes:
        pts = [(x * s, y * s) for x, y in sh.polygon.exterior.coords]
        draw.polygon(pts, fill=colours.get(sh.role, outline), outline=outline)


def _ring(centre, rx: float, ry: float, count: int, offset: float, make) -> list[motifs.Shape]:
    """``count`` motifs on an ellipse, each pointing outward: ``make(base, turn)`` draws one."""
    out = []
    for k in range(count):
        a = offset + 2 * math.pi * k / count
        base = (centre[0] + rx * math.cos(a), centre[1] + ry * math.sin(a))
        out += make(base, a - math.pi / 2)  # turning "up" (0, 1) to point along a
    return out


def _floral_corners_and_medallion(
    img: Image.Image,
    design: CarpetDesign,
    p: CarpetPalette,
    f0: float,
    fw: float,
    fl: float,
    s: float,
) -> None:
    """The lachak-toranj in flowers: a scalloped medallion holding a ring of palmettes with
    arabesques between them round an inner medallion and its rosette, a pendant (cartouche
    and palmette finial) at each end along the length, and quarter medallions of the same
    making in the field's corners."""
    W, L = design.width, design.length
    cx, cy = W / 2, L / 2
    m = min(fw, fl)
    on_ground = {  # motifs on the medallion's ground
        "petal": p.field,
        "body": p.star,
        "inner": p.medallion,
        "crown": p.guard,
        "heart": p.guard,
        "leaf": p.accent,
        "arabesque": p.star,
        "stem": p.accent,
        "bud": p.guard,
    }
    on_inner = {"petal": p.medallion, "heart": p.guard, "leaf": p.accent, "arabesque": p.guard}

    # Corners: drawn whole on a copy, pasted back through the field's mask.
    layer = img.copy()
    d = ImageDraw.Draw(layer)
    crx, cry = fw * 0.24, fl * 0.17
    for x, y in ((f0, f0), (W - f0, f0), (f0, L - f0), (W - f0, L - f0)):
        d.polygon(
            [(a * s, b * s) for a, b in scalloped((x, y), crx * 1.06, cry * 1.06, 20)],
            fill=p.outline,
        )
        d.polygon([(a * s, b * s) for a, b in scalloped((x, y), crx, cry, 20)], fill=p.border)
        corner_colours = {**on_ground, "petal": p.medallion, "body": p.field, "inner": p.guard}
        _fill(
            d,
            _ring(
                (x, y),
                crx * 0.55,
                cry * 0.55,
                8,
                0.0,
                lambda b, t: motifs.palmette(b, m * 0.075, lobes=5, turn=t),
            ),
            corner_colours,
            p.outline,
            s,
        )
        _fill(
            d,
            _ring(
                (x, y),
                crx * 0.55,
                cry * 0.55,
                8,
                math.pi / 8,
                lambda b, t: motifs.split_leaf(b, m * 0.05, turn=t),
            ),
            {"arabesque": p.medallion},
            p.outline,
            s,
        )
        _fill(
            d,
            motifs.rosette((x, y), m * 0.07, petals=8),
            {"petal": p.medallion, "heart": p.guard},
            p.outline,
            s,
        )
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rectangle([f0 * s, f0 * s, (W - f0) * s, (L - f0) * s], fill=255)
    img.paste(layer, mask=mask)

    draw = ImageDraw.Draw(img)
    rx, ry = m * 0.34, fl * 0.24
    # Pendants first, so the medallion's rim overlaps their stems.
    for side in (-1, 1):
        stem_end = (cx, cy + side * ry * 1.42)
        stem = motifs.thicken(np.array([(cx, cy + side * ry * 0.9), stem_end]), m * 0.02, m * 0.02)
        _fill(draw, [motifs.Shape(stem, "stem")], {"stem": p.outline}, p.outline, s)
        cart = (cx, cy + side * ry * 1.2)
        draw.polygon(
            [(a * s, b * s) for a, b in scalloped(cart, rx * 0.3, ry * 0.12, 12)], fill=p.outline
        )
        draw.polygon(
            [(a * s, b * s) for a, b in scalloped(cart, rx * 0.27, ry * 0.1, 12)], fill=p.medallion
        )
        _fill(
            draw,
            motifs.rosette(cart, ry * 0.075, petals=8),
            {"petal": p.field, "heart": p.guard},
            p.outline,
            s,
        )
        finial = motifs.palmette(stem_end, m * 0.1, lobes=5, turn=0.0 if side > 0 else math.pi)
        _fill(draw, finial, on_ground, p.outline, s)

    draw.polygon(
        [(a * s, b * s) for a, b in scalloped((cx, cy), rx * 1.05, ry * 1.04)], fill=p.outline
    )
    draw.polygon([(a * s, b * s) for a, b in scalloped((cx, cy), rx, ry)], fill=p.medallion)
    # A thin vine ring the palmettes stand on.
    vr = (rx * 0.5, ry * 0.5)
    draw.ellipse(
        [(cx - vr[0]) * s, (cy - vr[1]) * s, (cx + vr[0]) * s, (cy + vr[1]) * s],
        outline=p.accent,
        width=max(1, round(m * 0.012 * s)),
    )
    _fill(
        draw,
        _ring(
            (cx, cy),
            rx * 0.5,
            ry * 0.5,
            8,
            0.0,
            lambda b, t: motifs.palmette(b, m * 0.13, lobes=7, turn=t),
        ),
        on_ground,
        p.outline,
        s,
    )
    _fill(
        draw,
        _ring(
            (cx, cy),
            rx * 0.62,
            ry * 0.62,
            8,
            math.pi / 8,
            lambda b, t: motifs.split_leaf(b, m * 0.1, turn=t),
        ),
        on_ground,
        p.outline,
        s,
    )
    _fill(
        draw,
        _ring(
            (cx, cy),
            rx * 0.86,
            ry * 0.86,
            16,
            math.pi / 16,
            lambda b, t: [
                motifs.leaf(
                    b,
                    (
                        b[0] + math.cos(t + math.pi / 2) * m * 0.05,
                        b[1] + math.sin(t + math.pi / 2) * m * 0.05,
                    ),
                    m * 0.018,
                )
            ],
        ),
        on_ground,
        p.outline,
        s,
    )
    # Small rosettes between the vine ring and the inner medallion.
    _fill(
        draw,
        _ring(
            (cx, cy),
            rx * 0.41,
            ry * 0.4,
            8,
            math.pi / 8,
            lambda b, t: motifs.rosette(b, m * 0.03, petals=6),
        ),
        {"petal": p.field, "heart": p.guard},
        p.outline,
        s,
    )
    # The inner medallion and its rosette.
    draw.polygon(
        [(a * s, b * s) for a, b in scalloped((cx, cy), rx * 0.33, ry * 0.3, 16)], fill=p.outline
    )
    draw.polygon(
        [(a * s, b * s) for a, b in scalloped((cx, cy), rx * 0.31, ry * 0.28, 16)], fill=p.field
    )
    _fill(
        draw,
        _ring(
            (cx, cy),
            rx * 0.1,
            rx * 0.1,
            8,
            math.pi / 8,
            lambda b, t: motifs.split_leaf(b, m * 0.06, turn=t),
        ),
        on_inner,
        p.outline,
        s,
    )
    _fill(draw, motifs.rosette((cx, cy), m * 0.07, petals=12, heart=0.35), on_inner, p.outline, s)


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


# --------------------------------------------------------------------------- the finish

FRINGE = 0.07  # metres of fringe beyond each end
KILIM = 0.012  # the flat-woven band between the pile and the fringe
FRINGE_PITCH = 0.006  # metres between fringe threads
WARP = "#e8dcc4"  # undyed wool: the foundation and the fringe


def finish_carpet(img: Image.Image, design: CarpetDesign) -> Image.Image:
    """A rendered design made into a carpet: the pile (outlines softened as knotted wool
    softens them, a fibre grain along the warp, faint row-to-row variation), wear where feet
    go (paler, greyer pile and the pale warp showing through, mostly down the middle), and a
    fringe at each end (a flat-woven band, then knotted warp threads of uneven length).

    Returns RGBA, taller than the design by the fringe at each end (``FRINGE`` metres), with
    the gaps between fringe threads transparent. Seeded from the design: the same every
    build."""
    from zlib import crc32

    from PIL import ImageFilter

    from persian_light.core.materials import periodic_noise

    rng = np.random.default_rng(
        crc32(f"finish|{design.palette}|{design.width}|{design.length}".encode())
    )
    k = design.px_per_m
    w, h = img.size
    soft = np.asarray(img.filter(ImageFilter.GaussianBlur(0.0012 * k))).astype(float)

    # Pile: fine grain stretched along the warp (the image's y), and rows of knots a shade
    # apart (each row beaten down a little differently).
    grain = rng.normal(0, 1, (h // 3 + 1, w))
    grain = np.repeat(grain, 3, axis=0)[:h]
    rows = np.repeat(rng.normal(0, 1, h)[:, None], w, axis=1)
    pile = 1 + 0.035 * grain + 0.012 * rows

    # Wear: soft patches, likeliest along the carpet's middle (where people walk and kneel).
    n = max(w, h)
    patches = periodic_noise(n, k * 0.18, rng)[:h, :w]
    x = (np.arange(w) - w / 2) / (w / 2)
    lane = np.exp(-((x / 0.45) ** 2))[None, :]
    worn = np.clip((patches * 0.8 + lane * 0.5 - 0.5) / 0.6, 0, 1) ** 1.5 * 0.6
    grey = soft.mean(axis=2, keepdims=True)
    faded = soft * 0.78 + grey * 0.14 + 255 * 0.05  # flattened: a little paler and duller
    warp_rgb = np.array(hex_to_rgb(WARP), dtype=float)
    threads = (np.arange(w) % max(2, round(0.004 * k)) == 0)[None, :, None]  # the warp, every 4 mm
    faded = np.where(threads & (worn[..., None] > 0.4), faded * 0.6 + warp_rgb * 0.4, faded)
    rgb = soft * (1 - worn[..., None]) + faded * worn[..., None]
    rgb *= pile[..., None]

    # Fringe: the design plus FRINGE at each end, transparent but for the threads.
    f = round(FRINGE * k)
    band = max(1, round(KILIM * k))
    out = np.zeros((h + 2 * f, w, 4), dtype=float)
    out[f : f + h, :, :3] = rgb
    out[f : f + h, :, 3] = 255
    pitch = max(2, round(FRINGE_PITCH * k))
    thread_w = max(1, round(pitch * 0.55))
    for end in (0, 1):
        # The flat-woven band: the warp colour, with weft rows across it.
        y0, y1 = (f - band, f) if end == 0 else (f + h, f + h + band)
        out[y0:y1, :, :3] = warp_rgb * (0.9 + 0.1 * (np.arange(y1 - y0)[:, None, None] % 2))
        out[y0:y1, :, 3] = 255
        for x0 in range(0, w, pitch):
            length = round((f - band) * rng.uniform(0.75, 1.0))
            shade = warp_rgb * rng.uniform(0.85, 1.02)
            if end == 0:
                ys = slice(f - band - length, f - band)
            else:
                ys = slice(f + h + band, f + h + band + length)
            out[ys, x0 : x0 + thread_w, :3] = shade
            out[ys, x0 : x0 + thread_w, 3] = 255
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")
