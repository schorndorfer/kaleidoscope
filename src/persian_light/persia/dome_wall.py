"""The dome chamber's walls (pl-g4d): blind arches set back in two tiers under each wall's
great arch, as Persian dome chambers have them.

A stone skirting; three tall arches, the middle one the door's on the wall that has it, backed
with patterned brick; a tile band; three small arches above, backed with painted flowers; and a
cobalt border round the great arch. The face between is buff brick. The type is general, the
composition ours, like the room (docs/expert-review.md).

One image holds a whole wall, corner to corner.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from persian_light.core.bays import arch_rise
from persian_light.core.dome import Dome
from persian_light.core.mesh import Mesh, rgba
from persian_light.persia import motifs
from persian_light.persia.haft_rangi import BRICK, FLORAL, HALL_WALL, draw_brick, draw_floral
from persian_light.persia.palettes import hex_to_rgb, jitter_factor, shade
from persian_light.persia.tiles import TileDesign, render_tile

ASSET = "dome-wall"
PASSAGE_ASSET = "dome-passage"  # the vestibule's door has the same
BASE_ASSET = "dome-base"


@dataclass(frozen=True)
class Arch:
    center: float  # along the wall, from its middle
    width: float  # of the opening
    foot: float
    spring: float

    def outline(self, grow: float = 0.0) -> list[tuple[float, float]]:
        """The opening, or (``grow``) the shape that much wider each side."""
        w = self.width + 2 * grow
        xs = np.linspace(-w / 2, w / 2, 64)
        top = [(self.center + x, self.spring + arch_rise(w, x)) for x in xs]
        foot = max(self.foot - grow, 0.0)
        return [(self.center - w / 2, foot), *top, (self.center + w / 2, foot)]


@dataclass(frozen=True)
class WallDesign:
    half: float = 5.0  # half the wall's length
    spring: float = 4.0  # where its great arch springs
    height: float = 9.2  # the image's: above the great arch's top
    skirting: float = 0.9
    band: tuple[float, float] = (4.72, 5.04)
    border: float = 0.22  # round the great arch
    depth: float = 0.35  # how far the arches are set back
    edge: float = 0.08  # the cobalt edge round each opening
    frame: float = 0.12  # the turquoise frame round each arch's tiled rectangle
    px_per_m: int = 160
    arches: tuple[Arch, ...] = (
        Arch(0.0, 2.14, 0.0, 2.7),  # the door's
        Arch(-3.2, 1.8, 0.9, 2.7),
        Arch(3.2, 1.8, 0.9, 2.7),
        Arch(0.0, 1.6, 5.4, 6.4),
        Arch(-2.4, 1.2, 5.4, 6.1),
        Arch(2.4, 1.2, 5.4, 6.1),
    )


DESIGN = WallDesign()


def openings(d: WallDesign = DESIGN) -> list[list[tuple[float, float]]]:
    """The set-back arches, as outlines in the wall's coordinates."""
    return [a.outline() for a in d.arches]


class Canvas:
    """Drawing in the wall's coordinates, at twice the size, its middle in the middle."""

    def __init__(self, d: WallDesign, mode: str, fill):
        self.k = 2 * d.px_per_m
        self.d = d
        self.img = Image.new(mode, (round(2 * d.half * self.k), round(d.height * self.k)), fill)
        self.draw = ImageDraw.Draw(self.img)

    def at(self, points) -> list[tuple[float, float]]:
        return [((x + self.d.half) * self.k, (self.d.height - y) * self.k) for x, y in points]

    def fill(self, points, colour, sheet: Image.Image | None = None) -> None:
        """Fill an outline with a colour, or with ``sheet`` (as big as the canvas)."""
        if sheet is None:
            self.draw.polygon(self.at(points), fill=colour)
            return
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(self.at(points), fill=255)
        self.img.paste(sheet, (0, 0), mask)

    def finished(self) -> Image.Image:
        half = (self.img.width // 2, self.img.height // 2)
        return self.img.resize(half, Image.Resampling.BOX)


def rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def repeated(tile: Image.Image, size: tuple[int, int]) -> Image.Image:
    """``tile`` over a sheet, a corner of it on the sheet's middle line."""
    out = Image.new("RGB", size)
    first = (size[0] // 2) % tile.width - tile.width
    for x in range(first, size[0], tile.width):
        for y in range(0, size[1], tile.height):
            out.paste(tile, (x, y))
    return out


def draw_bricks(c: Canvas) -> None:
    """Buff brick in running bond over the whole wall, as the Glass Hall's."""
    bw, bh, gap = 0.238, 0.05, 0.012  # 40 to the wall's length
    d = c.d
    c.fill(rect(-d.half, 0, d.half, d.height), hex_to_rgb(HALL_WALL["joint"]))
    for course in range(math.ceil(d.height / (bh + gap))):
        y = course * (bh + gap)
        for i in range(-21, 21):
            x = (i + 0.5 * (course % 2)) * (bw + gap)
            f = jitter_factor((i * 1.3 + 0.2, course * 0.7 + 0.5), amount=0.09)
            c.fill(rect(x, y, x + bw, y + bh), shade(HALL_WALL["brick"], f))


@cache
def render_wall(d: WallDesign = DESIGN) -> Image.Image:
    """The wall's own colours, unlit; the arches' backs as if seen straight on."""
    cobalt, turquoise = hex_to_rgb(FLORAL["crown"]), hex_to_rgb(BRICK["turquoise"])
    c = Canvas(d, "RGB", 0)
    size = c.img.size
    star = TileDesign("4.8.8", 62, "qajar-rose", period=0.5, px_per_m=c.k)
    stars = repeated(render_tile(star), size)
    brick = Image.new("RGB", (round(0.6 * c.k),) * 2)
    draw_brick(brick, brick.width)
    floral = Image.new("RGB", (round(1.2 * c.k),) * 2, hex_to_rgb(FLORAL["ground"]))
    draw_floral(floral, 1.2, floral.width)
    bricks, flowers = repeated(brick, size), repeated(floral, size)

    draw_bricks(c)
    # The skirting: pale slabs a metre long.
    for i in range(-5, 5):
        stone = shade(HALL_WALL["skirting"], jitter_factor((i + 0.5, 0.3), amount=0.06))
        c.fill(rect(i + 0.004, 0, i + 0.996, d.skirting - 0.03), stone)
    c.fill(rect(-d.half, d.skirting - 0.03, d.half, d.skirting), turquoise)
    # The band: cobalt between turquoise lines, with rosettes.
    y0, y1 = d.band
    c.fill(rect(-d.half, y0, d.half, y1), turquoise)
    c.fill(rect(-d.half, y0 + 0.03, d.half, y1 - 0.03), cobalt)
    for i in range(-12, 13):
        for s in motifs.rosette((i * 0.4, (y0 + y1) / 2), 0.1, 8, 0.35):
            colour = FLORAL["ground" if s.role == "petal" else "heart"]
            c.fill(s.polygon.exterior.coords, hex_to_rgb(colour))
    # Each arch in its tiled rectangle.
    for a in d.arches:
        half = a.width / 2 + 0.22
        top = a.spring + arch_rise(a.width, 0.0) + 0.16
        foot = max(a.foot, d.skirting)
        c.fill(rect(a.center - half, foot, a.center + half, top), turquoise)
        inner = half - d.frame / 2
        c.fill(rect(a.center - inner, foot, a.center + inner, top - d.frame / 2), None, stars)
        c.fill(a.outline(d.edge), cobalt)
        back = bricks if a.foot < y0 else flowers
        c.fill(a.outline(), None, ImageChops.offset(back, round(a.center * c.k), 0))
    # Beyond the great arch's border only the pendentives' lap shows: cobalt to the edge.
    t = np.linspace(0, math.pi, 129)
    r = d.half - d.border
    ring = [(r * math.cos(q), d.spring + r * math.sin(q)) for q in t]
    line = [(x * (1 + 0.03 / r), d.spring + (y - d.spring) * (1 + 0.03 / r)) for x, y in ring]
    for inside, colour in ((ring, turquoise), (line, cobalt)):
        left, right = inside[-1][0], inside[0][0]
        outer = [(d.half, d.spring), (d.half, d.height), (-d.half, d.height), (-d.half, d.spring)]
        c.fill([*outer, (left, d.spring), *inside[::-1], (right, d.spring)], colour)
    return c.finished()


@cache
def render_mask(d: WallDesign = DESIGN) -> Image.Image:
    """White inside the set-back arches, black on the wall's face (as the court's façade's)."""
    c = Canvas(d, "L", 0)
    for o in openings(d):
        c.fill(o, 255)
    return c.finished()


LAP = 0.012  # m past each face: the exported walls stand 1 cm into their rooms (WALL_INSET)
PASSAGE = {"stone": HALL_WALL["skirting"], "brick": HALL_WALL["brick"], "edge": FLORAL["crown"]}


def passage_mesh(
    outline,
    depth: float,
    d: WallDesign = DESIGN,
    colours: dict[str, str] = PASSAGE,
    skirting: float | None = None,
    edge: float | None = None,
) -> Mesh:
    """The lining of the door through the wall's thickness: its sides and the underside of its
    arch. ``outline`` is the door's, from its foot up and over; in plan coordinates, x along the
    wall, y from 0 at the chamber's face to ``-depth`` at the court's, z up. Stone as high as the
    skirting, then brick, with the arch's cobalt edge turning the corner at each face; another
    room's walls give their own ``colours`` (for "stone", "brick" and "edge") and heights."""
    skirting = d.skirting if skirting is None else skirting
    e = d.edge if edge is None else edge
    points = [tuple(map(float, q)) for q in outline]
    (xl, _), (xr, _) = points[0], points[-1]
    points = [points[0], (xl, skirting), *points[1:-1], (xr, skirting), points[-1]]
    ys = (LAP, -e, e - depth, -depth - LAP)
    verts, faces, colors, parts = [], [], [], []
    for (x0, z0), (x1, z1) in zip(points[:-1], points[1:], strict=True):
        for k, (y0, y1) in enumerate(zip(ys[:-1], ys[1:], strict=True)):
            part = "edge" if k != 1 else "stone" if max(z0, z1) <= skirting + 1e-9 else "brick"
            n = len(verts)
            verts += [(x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0)]
            faces += [(n, n + 1, n + 2), (n, n + 2, n + 3)]  # looking into the passage
            colors += [rgba(colours[part])] * 4
            parts += [part] * 2
    return Mesh(
        np.array(verts), np.array(faces, dtype=np.int64), np.array(colors, dtype=np.uint8), parts
    )


def base_mesh(dome: Dome, wall: float, over: float) -> Mesh:
    """The chamber's outside, under its drum: a brick box a wall's thickness round the room, a
    cobalt line at its top, and the flat roof between it and the drum. On the court's side it
    starts ``over`` m up, behind the court's own wall, which has the door.

    In plan coordinates about the chamber's middle, the court toward -y. Faces look in, as the
    dome's do: renderers light a shell's back as outside."""
    h, top, line = dome.half + wall - 0.02, dome.drum_foot, 0.3
    verts, faces, colors, parts = [], [], [], []

    def add(points, part: str, color: str) -> None:
        n = len(verts)
        verts.extend(points)
        for i in range(1, len(points) - 1):
            a, b, c = (np.array(points[k]) for k in (0, i, i + 1))
            inward = np.array([0.0, 0.0, top / 2]) - (a + b + c) / 3
            flip = np.dot(np.cross(b - a, c - a), inward) < 0
            faces.append((n, n + i + 1, n + i) if flip else (n, n + i, n + i + 1))
            parts.append(part)
        colors.extend([rgba(color)] * len(points))

    corners = [(-h, -h), (h, -h), (h, h), (-h, h)]
    for k, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1], strict=True)):
        foot = over if k == 0 else 0.0
        for z0, z1, part in ((foot, top - line, "brick"), (top - line, top, "edge")):
            add([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], part, PASSAGE[part])
    # From the drum's circle straight out to the square, a ray to each corner among them.
    rays = np.linspace(0, 2 * math.pi, 65)
    for a, b in zip(rays[:-1], rays[1:], strict=True):
        ring = []
        for t, outer in ((a, False), (b, False), (b, True), (a, True)):
            c, s = math.cos(t), math.sin(t)
            k = h / max(abs(c), abs(s)) if outer else dome.half
            ring.append((k * c, k * s, top))
        add(ring, "roof", HALL_WALL["brick"])
    return Mesh(
        np.array(verts), np.array(faces, dtype=np.int64), np.array(colors, dtype=np.uint8), parts
    )
