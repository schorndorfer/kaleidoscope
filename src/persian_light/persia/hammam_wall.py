"""The baths' walls (pl-g4d): stone at the foot, where the water splashes; a band of glazed tile;
lime plaster above, mottled as a trowel leaves it; flat panels of turquoise and cream tile, framed,
where the doors are cut; and niches set back, palest of all, to catch the lamps.

Two designs, one image a whole wall each, corner to corner:
- the cold hall's (6 m): a panel in the middle, where the stair's door comes in, and a niche
  either side at the bent passage's door's place, so on the east wall that door stands in a
  niche's frame;
- the hot hall's (three bays of 3.6 m): the panel in the middle bay, where the passage's door is,
  a niche in each outer bay, and stone piers where the vaults' arches come down to the wall.

The composition is ours (docs/expert-review.md): bath walls were often plain lime plaster over a
stone dado, with tile in the grander ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

import numpy as np
from PIL import Image

from persian_light.core.materials import plaster
from persian_light.persia.dome_wall import Arch, Canvas, rect
from persian_light.persia.haft_rangi import BRICK, FLORAL, HALL_WALL
from persian_light.persia.palettes import hex_to_rgb, jitter_factor, shade

COLD_ASSET = "hammam-cold-wall"
HOT_ASSET = "hammam-hot-wall"
LIME = "#e2d6c2"  # whitewashed lime, a little warmer than the vaults
NICHE = "#efe6d4"  # the niches' backs: the palest thing here, to catch the lamps
CREAM = "#e9dcc0"  # the panels' cream tiles
PIER = "#bfb29b"  # as the columns' bases
# The doors' linings through the walls between the rooms (dome_wall.passage_mesh's parts).
PASSAGE = {"stone": HALL_WALL["skirting"], "brick": LIME, "edge": BRICK["turquoise"]}


@dataclass(frozen=True)
class BathWall:
    half: float  # half the wall's length
    height: float  # the image's: above the vaults' arches over the wall
    panel: Arch  # flat and tiled, in the middle
    niches: tuple[Arch, ...]  # set back
    piers: tuple[float, ...] = ()  # where arches come down to the wall, along it
    pier_width: float = 0.4
    spring: float = 3.0  # the piers' tops
    dado: float = 1.0
    band: float = 0.16  # the tile band over the dado
    depth: float = 0.3  # how far the niches are set back
    edge: float = 0.07  # the turquoise frame round each opening
    px_per_m: int = 150


DOOR = (1.3, 1.85)  # hammam.DOOR_WIDTH, DOOR_HEIGHT (not imported: hammam imports this module)
COLD = BathWall(
    half=3.0,
    height=6.0,
    panel=Arch(0.0, 2.0, 0.0, 2.2),
    niches=(Arch(-1.8, DOOR[0], 0.0, DOOR[1]), Arch(1.8, DOOR[0], 0.0, DOOR[1])),
)
HOT = BathWall(
    half=5.4,
    height=6.0,
    panel=Arch(0.0, 2.2, 0.0, 2.0),
    niches=(Arch(-3.6, 1.6, 0.0, 1.9), Arch(3.6, 1.6, 0.0, 1.9)),
    piers=(-1.8, 1.8),
)


def openings(d: BathWall) -> list[list[tuple[float, float]]]:
    """The niches."""
    return [n.outline() for n in d.niches]


def _tiles(d: BathWall) -> Image.Image:
    """A field of 15 cm square tiles set on the diagonal over the whole canvas: cream, with
    every third place of every other row turquoise, and one in four of those cobalt."""
    sheet = Canvas(d, "RGB", hex_to_rgb(HALL_WALL["joint"]))
    h, gap = 0.15 / np.sqrt(2), 0.008  # half a tile's diagonal; half the joint
    turquoise, cobalt = BRICK["turquoise"], FLORAL["crown"]
    reach = int(d.half / (2 * h)) + 2
    for j in range(int(d.height / h) + 2):
        for i in range(-reach, reach):
            x, y = (2 * i + j % 2) * h, j * h
            pick = (i + j // 2) % 3 == 0 and j % 2 == 0
            colour = cobalt if pick and (i + j) % 4 == 0 else turquoise if pick else CREAM
            r = h - gap
            f = jitter_factor((i * 0.9 + 0.3, j * 0.7 + 0.1), amount=0.07)
            sheet.fill([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], shade(colour, f))
    return sheet.img


def _plaster(c: Canvas) -> Image.Image:
    tile = plaster(LIME, metres=2.0, px_per_m=c.k // 2, seed=7).image.resize((2 * c.k, 2 * c.k))
    out = Image.new("RGB", c.img.size)
    for x in range(0, c.img.width, tile.width):
        for y in range(0, c.img.height, tile.height):
            out.paste(tile, (x, y))
    return out


@cache
def render_wall(d: BathWall) -> Image.Image:
    """The wall's own colours, unlit; the niches' backs as if seen straight on."""
    turquoise = hex_to_rgb(BRICK["turquoise"])
    c = Canvas(d, "RGB", 0)
    c.img.paste(_plaster(c))
    slabs = int(np.ceil(d.half))
    for i in range(-slabs, slabs):  # slabs a metre long
        stone = shade(HALL_WALL["skirting"], jitter_factor((i + 0.5, 1.7), amount=0.07))
        c.fill(rect(i + 0.004, 0, i + 0.996, d.dado - 0.004), stone)
    _band(c)
    for x in d.piers:  # over the dado and band: the arches come down to the floor
        w = d.pier_width / 2
        c.fill(rect(x - w, 0, x + w, d.spring), hex_to_rgb(PIER))
        c.fill(rect(x - w - 0.03, d.spring - 0.12, x + w + 0.03, d.spring), turquoise)
    tiles = _tiles(d)
    c.fill(d.panel.outline(d.edge), turquoise)
    c.fill(d.panel.outline(), None, tiles)
    for n in d.niches:
        c.fill(n.outline(d.edge), turquoise)
        c.fill(n.outline(), hex_to_rgb(NICHE))
    return c.finished()


def _band(c: Canvas) -> None:
    """Glazed tile over the dado: turquoise, a cobalt square every 30 cm."""
    d = c.d
    y0, y1 = d.dado, d.dado + d.band
    c.fill(rect(-d.half, y0, d.half, y1), hex_to_rgb(HALL_WALL["joint"]))
    n = int(d.half / 0.15) + 1
    for i in range(-n, n):
        x = i * 0.15
        colour = FLORAL["crown"] if i % 2 == 0 else BRICK["turquoise"]
        c.fill(rect(x + 0.005, y0 + 0.012, x + 0.145, y1 - 0.012), hex_to_rgb(colour))


@cache
def render_mask(d: BathWall) -> Image.Image:
    """White inside the niches, black on the wall's face (as the vestibule's)."""
    c = Canvas(d, "L", 0)
    for o in openings(d):
        c.fill(o, 255)
    return c.finished()
