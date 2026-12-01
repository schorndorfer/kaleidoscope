"""Pages of a Persian manuscript: the Book in the hub, a *Divan* of Hafez (pl-eg7).

A *divan* page holds a block of couplets (*bayt*), one to a line, each couplet's two
half-lines (hemistichs, *mesrāʿ*) side by side: the first on the right, as Persian reads right
to left. The block is framed and its two columns divided by *jadval*: rules of gold edged
with black ink and a fine line of lapis outside. The outer and lower margins are the wider,
so facing pages mirror. An opening page carries a *sarlowh*, an illuminated headpiece: a
panel of gold and lapis with a lobed cartouche for the title, arabesques and palmettes (the
carpets' motifs, ``persia/motifs.py``), and a finial rising above it.

The page is drawn without its text: ``render_page`` returns the image and the boxes the text
goes in (the title's, then each couplet's right and left hemistich), as fractions of the page
(u across from the left, v down from the top), for the renderer to set the calligraphy in:
Godot shapes Persian script; Pillow here can't. The conventions are general (see
docs/references.md), to check in the expert review; the designs are ours.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from zlib import crc32

import numpy as np
from PIL import Image, ImageDraw

from persian_light.core.materials import periodic_noise
from persian_light.persia import motifs
from persian_light.persia.palettes import hex_to_rgb

PAPER = "#eee0c2"
INK = "#1d1712"
GOLD = "#c9a24b"
GOLD_DARK = "#9c7a2e"
LAPIS = "#1f3c88"
VERMILION = "#b23a2c"
GREEN = "#3f6b4a"


@dataclass(frozen=True)
class PageDesign:
    kind: str = "text"  # "text" (couplets) or "opening" (a sarlowh over fewer couplets)
    # Which page of the spread: a Persian book binds on the right and reads right to left,
    # so it opens on a right-hand page. The outer margin is on the page's outside.
    side: str = "right"
    width: float = 0.22  # metres
    height: float = 0.32
    px_per_m: int = 4000
    lines: int = 12  # couplets on a text page; an opening page holds fewer under its sarlowh
    seed: int = 1

    @property
    def size_px(self) -> tuple[int, int]:
        return round(self.width * self.px_per_m), round(self.height * self.px_per_m)


# Margins, as fractions of the page: inner (at the spine), outer, head, foot.
MARGIN = {"inner": 0.12, "outer": 0.19, "head": 0.10, "foot": 0.17}
SARLOWH = 0.27  # of the text block's height, on an opening page
GUTTER = 0.07  # between the two hemistich columns, of the block's width


@dataclass(frozen=True)
class TextBox:
    role: str  # "title" or "hemistich"
    line: int  # couplet number from the top (0 for the title)
    side: str  # "right" (the first hemistich) or "left"; "centre" for the title
    box: tuple[float, float, float, float]  # u0, v0, u1, v1, fractions of the page


def block(design: PageDesign) -> tuple[float, float, float, float]:
    """The text block (inside the jadval), as fractions of the page: u0, v0, u1, v1."""
    left = MARGIN["inner"] if design.side == "right" else MARGIN["outer"]
    right = MARGIN["outer"] if design.side == "right" else MARGIN["inner"]
    return left, MARGIN["head"], 1 - right, 1 - MARGIN["foot"]


def text_boxes(design: PageDesign) -> list[TextBox]:
    """Where the text goes: the title (an opening page's cartouche), then each couplet's
    right and left hemistich, top to bottom."""
    u0, v0, u1, v1 = block(design)
    out = []
    top = v0
    lines = design.lines
    if design.kind == "opening":
        h = (v1 - v0) * SARLOWH
        cu, cv = (u0 + u1) / 2, v0 + h * 0.55
        out.append(
            TextBox(
                "title",
                0,
                "centre",
                (cu - (u1 - u0) * 0.15, cv - h * 0.13, cu + (u1 - u0) * 0.15, cv + h * 0.13),
            )
        )
        top = v0 + h
        lines = max(1, round(design.lines * (1 - SARLOWH)))
    row = (v1 - top) / lines
    mid = (u0 + u1) / 2
    g = (u1 - u0) * GUTTER / 2
    pad = (u1 - u0) * 0.02
    for k in range(lines):
        a, b = top + k * row, top + (k + 1) * row
        out.append(TextBox("hemistich", k + 1, "right", (mid + g + pad, a, u1 - pad, b)))
        out.append(TextBox("hemistich", k + 1, "left", (u0 + pad, a, mid - g - pad, b)))
    return out


def render_page(design: PageDesign, supersample: int = 2) -> tuple[Image.Image, list[TextBox]]:
    """The page without its text, and the boxes its text goes in."""
    w, h = design.size_px
    W, H = w * supersample, h * supersample
    img = _paper(design, W, H)
    draw = ImageDraw.Draw(img)
    u0, v0, u1, v1 = block(design)
    X0, Y0, X1, Y1 = u0 * W, v0 * H, u1 * W, v1 * H
    unit = W / design.width / 1000  # pixels per millimetre

    def frame(x0: float, y0: float, x1: float, y1: float) -> None:
        """A jadval round a rectangle: lapis hairline, black, gold band, black."""
        for inset, colour, width in ((-2.2, LAPIS, 0.25), (-1.2, INK, 0.3), (0, INK, 0.3)):
            d = inset * unit
            draw.rectangle(
                [x0 + d, y0 + d, x1 - d, y1 - d], outline=colour, width=max(1, round(width * unit))
            )
        g = 1.2 * unit
        draw.rectangle(
            [x0 - g + 0.3 * unit, y0 - g + 0.3 * unit, x1 + g - 0.3 * unit, y1 + g - 0.3 * unit],
            outline=GOLD,
            width=max(1, round(0.6 * unit)),
        )

    top = Y0
    if design.kind == "opening":
        top = Y0 + (Y1 - Y0) * SARLOWH
        _sarlowh(img, draw, (X0, Y0, X1, top), unit, design)
    frame(X0, Y0, X1, Y1)
    # The column rule between the hemistichs: a gold band edged in black.
    mid = (X0 + X1) / 2
    g = (X1 - X0) * GUTTER / 2
    for x in (mid - g, mid + g):
        draw.line([(x, top), (x, Y1)], fill=INK, width=max(1, round(0.3 * unit)))
    draw.rectangle([mid - g + 0.5 * unit, top, mid + g - 0.5 * unit, Y1], fill=GOLD)
    for x in (mid - g + 0.5 * unit, mid + g - 0.5 * unit):
        draw.line([(x, top), (x, Y1)], fill=INK, width=max(1, round(0.2 * unit)))
    # A small gold rosette in the gutter at each couplet's middle, as manuscripts mark them.
    lines = len([b for b in text_boxes(design) if b.side == "right"])
    row = (Y1 - top) / lines
    for k in range(lines):
        c = (mid / unit, (top + (k + 0.5) * row) / unit)
        _fill(
            draw,
            motifs.rosette(c, g / unit * 0.75, petals=6, heart=0.4),
            {"petal": GOLD_DARK, "heart": VERMILION},
            None,
            unit,
        )
    out = img.resize((w, h), Image.Resampling.LANCZOS)
    return out, text_boxes(design)


def _paper(design: PageDesign, W: int, H: int) -> Image.Image:
    """Laid paper, sized and burnished: a warm ground with long fibres, faint foxing, and
    edges a little darker where hands have held it."""
    rng = np.random.default_rng(crc32(f"paper|{design.kind}|{design.side}|{design.seed}".encode()))
    n = max(W, H)
    cloud = periodic_noise(n, n * 0.08, rng)[:H, :W]
    fibre = rng.normal(0, 1, (H, W // 6 + 1)).repeat(6, axis=1)[:, :W]  # long along the page
    foxing = np.clip(periodic_noise(n, n * 0.012, rng)[:H, :W] - 0.72, 0, 1) * 2.5
    y, x = np.mgrid[0:H, 0:W]
    edge = np.minimum.reduce([x, W - 1 - x, y, H - 1 - y]) / (0.04 * W)
    handled = 1 - 0.08 * np.exp(-edge)
    shade = (1 + 0.025 * cloud + 0.012 * fibre) * handled
    rgb = np.array(hex_to_rgb(PAPER), float)[None, None, :] * shade[..., None]
    rgb -= foxing[..., None] * np.array([18.0, 30.0, 45.0])  # foxing browns: less blue
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def _sarlowh(
    img: Image.Image, draw: ImageDraw.ImageDraw, box, unit: float, design: PageDesign
) -> None:
    """The illuminated headpiece over the text block: a lapis panel inside a gold frame,
    arabesques and palmettes in gold on it, a lobed cartouche in the middle (for the title)
    on a gold ground, and a gold finial rising above the panel. Mirror-symmetric."""
    X0, Y0, X1, Y1 = box
    cx = (X0 + X1) / 2
    w, h = X1 - X0, Y1 - Y0
    # The panel: lapis, inside a gold band.
    pad = 1.6 * unit
    draw.rectangle([X0, Y0, X1, Y1], fill=GOLD)
    draw.rectangle(
        [X0 + pad, Y0 + pad, X1 - pad, Y1 - pad],
        fill=LAPIS,
        outline=INK,
        width=max(1, round(0.3 * unit)),
    )
    mm = 1 / unit
    on_lapis = {
        "petal": GOLD,
        "body": VERMILION,
        "inner": GOLD,
        "crown": GOLD,
        "heart": VERMILION,
        "leaf": GREEN,
        "arabesque": GOLD,
        "stem": GOLD,
        "bud": GOLD,
    }
    cy = Y0 + h * 0.55
    # Scrolling vines from the cartouche to each end, mirrored, with palmettes on their crests.
    for side in (-1, 1):
        t = np.linspace(0, 1, 160)
        x0, x1 = (
            w * 0.27,
            w * 0.5 - pad - 5 * unit,
        )  # from past the cartouche to 5 mm short of the frame
        xs = cx + side * (x0 + t * (x1 - x0))
        ys = cy + h * 0.2 * np.sin(t * 2 * math.pi)  # one crest down, one up
        pts = np.column_stack([xs, ys]) * mm
        first = 1 if side > 0 else -1
        _fill(
            draw,
            motifs.vine(
                pts, h * 0.025 * mm, h * 0.16 * mm, h * 0.13 * mm, buds=True, first_side=first
            ),
            on_lapis,
            INK,
            unit,
        )
        for tt in (0.25, 0.75):  # a palmette on each crest, pointing away from the middle line
            px = cx + side * (x0 + tt * (x1 - x0))
            up = tt > 0.5
            base = (px * mm, (cy + (-1 if up else 1) * h * 0.2) * mm)
            _fill(
                draw,
                motifs.palmette(base, h * 0.22 * mm, lobes=5, turn=math.pi if up else 0.0),
                on_lapis,
                INK,
                unit,
            )
    # Small gold rosettes in the lapis above and below the cartouche.
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = ((cx + sx * w * 0.15) * mm, (cy + sy * h * 0.31) * mm)
            _fill(
                draw,
                motifs.rosette(c, h * 0.05 * mm, petals=8, heart=0.4),
                {"petal": GOLD, "heart": VERMILION},
                INK,
                unit,
            )
    # The cartouche: lobed, gold-edged, on a paper ground (the title is written on it).
    rx, ry = w * 0.2, h * 0.21
    cart = _lobed((cx, cy), rx * 1.08, ry * 1.12)
    draw.polygon([tuple(p) for p in cart], fill=GOLD, outline=INK)
    draw.polygon([tuple(p) for p in _lobed((cx, cy), rx, ry)], fill=PAPER, outline=INK)
    # Split-leaf arabesques at the cartouche's two ends, pointing outward.
    for side in (-1, 1):
        base = ((cx + side * rx * 1.05) * mm, cy * mm)
        _fill(
            draw,
            motifs.split_leaf(base, h * 0.22 * mm, turn=-side * math.pi / 2),
            {"arabesque": GOLD},
            INK,
            unit,
        )
    # The finial: a gold palmette rising above the panel's middle, with a rosette at its foot.
    _fill(
        draw,
        motifs.palmette((cx * mm, Y0 * mm + 0.5), h * 0.34 * mm, lobes=7, turn=math.pi),
        {**on_lapis, "petal": GOLD, "body": LAPIS, "inner": GOLD},
        INK,
        unit,
    )
    _fill(
        draw,
        motifs.rosette((cx * mm, Y0 * mm), h * 0.06 * mm, petals=8, heart=0.4),
        {"petal": GOLD, "heart": VERMILION},
        INK,
        unit,
    )


def _lobed(c, rx: float, ry: float, lobes: int = 4, n: int = 240) -> np.ndarray:
    """A cartouche: an ellipse pinched into rounded lobes at its ends (a pointed end on the
    long axis, scallops along it), mirror-symmetric both ways."""
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    r = 1 + 0.07 * np.cos(2 * lobes * t) + 0.12 * np.cos(t) ** 8
    return np.column_stack([c[0] + rx * r * np.cos(t), c[1] + ry * r * np.sin(t)])


def _fill(
    draw: ImageDraw.ImageDraw, shapes, colours: dict[str, str], outline: str | None, unit: float
) -> None:
    """Motif shapes (in millimetres) drawn in pixels, coloured by role."""
    for sh in shapes:
        pts = [(x * unit, y * unit) for x, y in sh.polygon.exterior.coords]
        draw.polygon(pts, fill=colours.get(sh.role, GOLD), outline=outline)
