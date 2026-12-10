"""The vestibule's walls (pl-g4d): plainer than the rooms beyond it, so the court is a release.

Buff brick over a stone skirting; in the middle of each wall a pointed panel of patterned brick,
flat, where the doors are cut (the court's fills it, the bath's is smaller); a niche either side,
set back and plastered; one cobalt line under the ceiling. The composition is ours
(docs/expert-review.md). One image holds a whole wall, corner to corner.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from PIL import Image

from persian_light.persia.dome_wall import Arch, Canvas, draw_bricks, rect, repeated
from persian_light.persia.haft_rangi import BRICK, FLORAL, HALL_WALL, draw_brick
from persian_light.persia.palettes import hex_to_rgb, jitter_factor, shade

ASSET = "vestibule-wall"
PLASTER = "#d8c3a0"  # the niches' backs: the palest thing here, to catch the lamp


@dataclass(frozen=True)
class WallDesign:
    half: float = 3.0  # half the wall's length
    height: float = 4.5
    skirting: float = 0.9
    line: tuple[float, float] = (4.3, 4.42)  # under the ceiling
    depth: float = 0.3  # how far the niches are set back
    edge: float = 0.06  # the cobalt edge round each opening
    px_per_m: int = 200


DESIGN = WallDesign()
PANEL = Arch(0.0, 2.14, 0.0, 2.7)  # the court door's arch
NICHES = (Arch(-2.05, 0.96, 1.1, 2.1), Arch(2.05, 0.96, 1.1, 2.1))


def panel() -> list[tuple[float, float]]:
    """The flat panel in the middle, as an outline in the wall's coordinates."""
    return PANEL.outline()


def openings() -> list[list[tuple[float, float]]]:
    """The niches."""
    return [n.outline() for n in NICHES]


@cache
def render_wall(d: WallDesign = DESIGN) -> Image.Image:
    """The wall's own colours, unlit; the niches' backs as if seen straight on."""
    cobalt, turquoise = hex_to_rgb(FLORAL["crown"]), hex_to_rgb(BRICK["turquoise"])
    c = Canvas(d, "RGB", 0)
    brick = Image.new("RGB", (round(0.6 * c.k),) * 2)
    draw_brick(brick, brick.width)
    draw_bricks(c)
    for i in range(-3, 3):  # slabs a metre long
        stone = shade(HALL_WALL["skirting"], jitter_factor((i + 0.5, 0.7), amount=0.06))
        c.fill(rect(i + 0.004, 0, i + 0.996, d.skirting - 0.03), stone)
    c.fill(rect(-d.half, d.skirting - 0.03, d.half, d.skirting), turquoise)
    c.fill(rect(-d.half, d.line[0], d.half, d.line[1]), cobalt)
    c.fill(PANEL.outline(d.edge), cobalt)
    c.fill(panel(), None, repeated(brick, c.img.size))
    for n in NICHES:
        c.fill(n.outline(d.edge), cobalt)
        c.fill(n.outline(), hex_to_rgb(PLASTER))
    return c.finished()


@cache
def render_mask(d: WallDesign = DESIGN) -> Image.Image:
    """White inside the niches, black on the wall's face (as the court's facade's)."""
    c = Canvas(d, "L", 0)
    for o in openings():
        c.fill(o, 255)
    return c.finished()
