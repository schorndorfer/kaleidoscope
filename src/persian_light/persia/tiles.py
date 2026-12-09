"""Glazed tilework: Hankin star patterns rendered as seamless, repeating textures.

Qajar buildings such as Nasir al-Mulk cover their vaults and arches in *haft-rangi*
("seven-colour") tiles: square glazed tiles, painted before firing, set edge to edge so
the pattern runs across the joints. Here the pattern is a Hankin star pattern on a square
lattice (4.8.8 or 4.4.4.4), and the texture is one period of it, so it repeats without a
seam. The joints between the square tiles show as thin pale lines, and each tile's glaze
comes out a touch lighter or darker, like hand-fired tiles; within a tile the glaze pools a
little unevenly, and an old glaze is crazed with hairline cracks.

Texture coordinates for a surface are its distance along the surface divided by the
design's ``period`` (see ``persia.vaults``), so one repeat of the texture is ``period``
metres on the building.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from persian_light.core.materials import periodic_noise
from persian_light.core.tilings import archimedean
from persian_light.persia import haft_rangi
from persian_light.persia.palettes import hex_to_rgb, jitter_factor, shade
from persian_light.persia.pattern import star_pattern

SQUARE_LATTICES = ("4.4.4.4", "4.8.8")


@dataclass(frozen=True)
class TilePalette:
    """Colours by role. Each polygon of the tiling holds a Hankin star whose points touch
    the middles of its edges; the star is filled with the ground colour, so what shows of
    the polygon's own colour is its corners, between the star points. Where four corners
    meet round a small square they read as a four-petalled flower."""

    corners: str  # the corners of the large polygons (octagons)
    ground: str  # the stars themselves, which join up into one network
    rosette: str  # the heart of each large star
    small: str  # the corners of the small polygons (squares)
    line: str  # the outlines painted round every shape
    joint: str  # the mortar between tiles


TILE_PALETTES: dict[str, TilePalette] = {
    # Rose petals round blue diamonds, on ivory: the vaults of the Pink Mosque, mostly pale so the
    # coloured light from the glass shows on them.
    "qajar-rose": TilePalette("#cf6f84", "#f0e5d3", "#e8b34a", "#2f5d9e", "#5a2f36", "#ddd0bc"),
    # Ivory petals on rose: the faces of the arches.
    "qajar-arch": TilePalette("#f0e5d3", "#c98a7e", "#2f5d9e", "#e8b34a", "#4a2328", "#b88378"),
    # Ivory petals on cobalt: the undersides (soffits) of the arches.
    "qajar-cobalt": TilePalette("#f0e5d3", "#2f5d9e", "#e8b34a", "#cf6f84", "#141c33", "#3a5f93"),
}


@dataclass(frozen=True)
class TileDesign:
    tiling: str  # a tiling on a square lattice: "4.8.8" or "4.4.4.4"
    contact_angle: float
    palette: str  # a key of TILE_PALETTES
    period: float  # metres covered by one repeat of the texture
    tile_size: float = 0.2  # glazed tiles are about this square; 0 for no joints
    px_per_m: int = 512
    # What's painted: "stars" (the Hankin pattern, in the palette), "floral" (a painted
    # field of flowers, haft_rangi.py) or "brick" (patterned brick, unglazed joints).
    motif: str = "stars"

    @property
    def period_px(self) -> int:
        return round(self.period * self.px_per_m)

    @property
    def tiles_per_period(self) -> int:
        """Glazed tiles along each side of one repeat (0: no joints)."""
        return max(1, round(self.period / self.tile_size)) if self.tile_size > 0 else 0


def render_tile(
    design: TileDesign, repeats: tuple[int, int] = (1, 1), *, supersample: int = 2
) -> Image.Image:
    """``repeats`` periods of the design (across, down) as an RGB image.

    The pattern is drawn with a period's margin all round, scaled down, and the middle
    cropped out, so the edges filter as they would in the middle and the image wraps.
    """
    spec = archimedean(design.tiling)
    if design.tiling not in SQUARE_LATTICES:
        raise ValueError(f"tiles need a square lattice ({', '.join(SQUARE_LATTICES)})")
    p = TILE_PALETTES[design.palette]
    ss = supersample
    period = design.period_px * ss  # canvas pixels per repeat
    nx, ny = repeats[0] + 2, repeats[1] + 2  # with one period of margin on each side
    W, H = nx * period, ny * period
    edge = period / spec.a[0]  # the lattice vector is one period long

    if design.motif != "stars":
        img = Image.new("RGB", (W, H), haft_rangi.FLORAL["ground"])
        if design.motif == "floral":
            haft_rangi.draw_floral(img, design.period, period)
        elif design.motif == "brick":
            haft_rangi.draw_brick(img, period)
        else:
            raise ValueError(f"unknown tile motif {design.motif!r}")
        _glaze_and_joints(img, design, period)
        w, h = design.period_px * nx, design.period_px * ny
        m = design.period_px
        return img.resize((w, h), Image.Resampling.LANCZOS).crop((m, m, w - m, h - m))

    img = Image.new("RGB", (W, H), p.ground)
    draw = ImageDraw.Draw(img)

    def poly(pts: np.ndarray, fill: str) -> None:
        draw.polygon([tuple(q) for q in pts], fill=fill)

    def outline(pts: np.ndarray, width: float) -> None:
        seq = [tuple(q) for q in pts] + [tuple(pts[0])]
        draw.line(seq, fill=p.line, width=max(1, round(width)), joint="curve")

    # Lattice points at the image corners: the largest polygon (the octagon) sits at
    # texture (0, 0), which the surfaces put at the centre of what they cover.
    cells = star_pattern(design.tiling, design.contact_angle, (0, 0, W, H), edge=edge)
    for c in cells:
        poly(c.tile.vertices, p.corners if c.rank == 0 else p.small)
        poly(c.star.outline, p.ground)
        if c.rosette is not None:
            poly(c.rosette, p.rosette)
    for c in cells:
        outline(c.star.outline, 0.02 * edge)
        if c.rosette is not None:
            outline(c.rosette, 0.018 * edge)

    _glaze_and_joints(img, design, period)

    w, h = design.period_px * nx, design.period_px * ny
    small = img.resize((w, h), Image.Resampling.LANCZOS)
    m = design.period_px
    return small.crop((m, m, w - m, h - m))


def _glaze_and_joints(img: Image.Image, design: TileDesign, period: int) -> None:
    """Shade each glazed tile slightly, and draw the joints between them."""
    k = design.tiles_per_period
    if k == 0:
        return
    W, H = img.size
    step = period / k
    a = np.asarray(img).astype(np.float64)
    for i in range(round(W / step)):
        for j in range(round(H / step)):
            # Index within one period, so every repeat gets the same tiles.
            f = jitter_factor((i % k + 0.37, j % k + 0.71), amount=0.04)
            a[round(j * step) : round((j + 1) * step), round(i * step) : round((i + 1) * step)] *= f
    # Glaze pooling and crazing, made for one period and repeated, so the texture still wraps.
    surface = _glaze_surface(period, k, design)
    reps = (int(np.ceil(H / period)), int(np.ceil(W / period)))
    a *= np.tile(surface, reps)[:H, :W, None]
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(out)
    _chips(draw, design, period, k, W, H)
    joint = shade(TILE_PALETTES[design.palette].joint, 1.0)
    width = max(1, round(0.004 * design.px_per_m * period / design.period_px))
    for i in range(round(W / step) + 1):
        x = round(i * step)
        draw.line([(x, 0), (x, H)], fill=joint, width=width)
    for j in range(round(H / step) + 1):
        y = round(j * step)
        draw.line([(0, y), (W, y)], fill=joint, width=width)
    img.paste(out)


CHIP_CHANCE = 0.12  # of a tile corner losing a flake of glaze
CLAY = "#c9a27e"  # the fired body under the glaze


def _chips(
    draw: ImageDraw.ImageDraw, design: TileDesign, period: int, k: int, W: int, H: int
) -> None:
    """Here and there a tile has lost a small flake of glaze at a corner, showing the clay
    beneath: chosen for one period (seeded from the design) and drawn in every repeat."""
    key = f"chips|{design.tiling}|{design.palette}|{design.contact_angle}".encode()
    rng = np.random.default_rng(zlib.crc32(key))
    step = period / k
    flakes = []
    for i in range(k + 1):
        for j in range(k + 1):
            if rng.random() < CHIP_CHANCE:
                size = step * rng.uniform(0.04, 0.09)
                angles = np.sort(rng.uniform(0, 2 * np.pi, 7))
                radii = size * rng.uniform(0.5, 1.0, 7)
                shape = np.column_stack([np.cos(angles), np.sin(angles)]) * radii[:, None]
                flakes.append((i * step, j * step, shape))
    for rx in range(int(np.ceil(W / period)) + 1):
        for ry in range(int(np.ceil(H / period)) + 1):
            for x, y, shape in flakes:
                pts = shape + (x + rx * period, y + ry * period)
                draw.polygon([tuple(p) for p in pts], fill=CLAY)


CRAZE_CELLS_PER_TILE = 14  # hairline cracks: about this many crazed islands to a tile
CRAZE_DEPTH = 0.07  # how much a crack darkens the glaze
POOLING = 0.03  # the glaze's unevenness within a tile, ±


def _glaze_surface(period: int, k: int, design: TileDesign) -> np.ndarray:
    """A brightness factor for one period: the glaze pooling unevenly (soft noise a few
    centimetres across), times crazing (the edges of a seamless Voronoi pattern: the
    hairline cracks of an old glaze, irregular islands a few centimetres wide)."""
    # A stable seed from the design (Python's hash() of a string changes from run to run).
    key = f"{design.tiling}|{design.palette}|{design.contact_angle}".encode()
    rng = np.random.default_rng(zlib.crc32(key))
    pooling = 1 + POOLING * periodic_noise(period, period / k * 0.35, rng)
    count = max(4, CRAZE_CELLS_PER_TILE * k * k)
    seeds = rng.uniform(0, period, (count, 2))
    # The nearest and second-nearest seed to each pixel, wrapping round the period: a crack
    # runs where the two are nearly as close.
    yy, xx = np.mgrid[0:period, 0:period].astype(np.float64)
    first = np.full((period, period), np.inf)
    second = np.full((period, period), np.inf)
    for sx, sy in seeds:
        dx = np.abs(xx - sx)
        dy = np.abs(yy - sy)
        d = np.hypot(np.minimum(dx, period - dx), np.minimum(dy, period - dy))
        closer = d < first
        second = np.where(closer, first, np.minimum(second, d))
        first = np.where(closer, d, first)
    width = max(0.6, period / k * 0.004)  # a hairline: a fraction of a millimetre
    crack = np.exp(-(((second - first) / width) ** 2))
    return pooling * (1 - CRAZE_DEPTH * crack)


def palette_rgb(name: str) -> dict[str, tuple[int, int, int]]:
    """Palette colours as RGB, for tests and tools."""
    p = TILE_PALETTES[name]
    return {k: hex_to_rgb(getattr(p, k)) for k in p.__dataclass_fields__}
