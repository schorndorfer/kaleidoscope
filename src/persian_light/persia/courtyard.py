"""The courtyard: a chahar bagh with a long reflecting pool, after Nasir al-Mulk in Shiraz.

At Nasir al-Mulk the winter hall's stained-glass doors open east onto a courtyard with a
long pool down its middle and planted beds either side. Ours sits where that courtyard
would: its west wall is the Glass Hall's glass wall (x = 6.5), so the two spaces can be
joined later (pl-psu.4). It is open to the sky; the sun reaches the paving through the
open top, and the walls cast exact shadows.

The garden is a *chahar bagh* ("four gardens"): two axes cross at the middle and divide
four planted beds. Here the north–south axis is water, a long raised pool that doubles
the arcades and the sky, with paving either side; the east–west axis is a paved path
that meets the pool at its middle.

The walls are two storeys of blind pointed arches framed in tile, drawn as a texture
(``render_facade``): one bay repeats along every wall, and every wall is a whole number
of bays long, so bays meet the corners cleanly.

Dimensions are estimates in the spirit of the building, not measurements.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

from persian_light.core.bays import arch_rise
from persian_light.core.layout import GardenBed, Layout, Pool, Room, Tree, View
from persian_light.persia.birds import court_birds
from persian_light.persia.garden import PLANTING_ASSET, Planting
from persian_light.persia.palettes import hex_to_rgb
from persian_light.persia.tiles import TileDesign, render_tile
from persian_light.persia.trees import PALMS, VARIANTS, bed_trees, tree_at

# The courtyard's plan: east of the Glass Hall, sharing its glass wall.
COURT_X0 = 6.5
FACADE_BAY = 3.6  # one arcade bay of the façades, metres
COURT_WIDTH = 7 * FACADE_BAY  # 25.2 m, east–west: an odd count puts a bay on the axis
COURT_LENGTH = 10 * FACADE_BAY  # 36 m, north–south
COURT_HEIGHT = 7.0
COURT_X1 = COURT_X0 + COURT_WIDTH
COURT_CX = (COURT_X0 + COURT_X1) / 2

COURT_FACADE_ASSET = "courtyard-facade"
COURT_BED_ASSET = "garden-bed"
POOL_TILES_ASSET = "pool-tiles"  # the pools' floors and sides, seen through the water

POOL = Pool(center=(COURT_CX, 0.0), width=3.0, length=24.0)
CROSS_PATH = 4.0  # the east–west path between the beds, metres
EDGE_PATH = 2.6  # paving between the beds and the walls
POOL_PATH = 2.0  # paving between the pool's rim and the beds


def courtyard_beds(asset: str = COURT_BED_ASSET) -> tuple[GardenBed, ...]:
    """Four beds, one in each quarter: between the pool's paths and the walls, either side
    of the cross path."""
    rim_x0, _, rim_x1, _ = POOL.footprint.bounds
    west = (COURT_X0 + EDGE_PATH, rim_x0 - POOL_PATH)
    east = (rim_x1 + POOL_PATH, COURT_X1 - EDGE_PATH)
    z_far = COURT_LENGTH / 2 - EDGE_PATH
    z_near = CROSS_PATH / 2
    beds = []
    for x0, x1 in (west, east):
        for z0, z1 in ((-z_far, -z_near), (z_near, z_far)):
            beds.append(
                GardenBed(
                    ((x0 + x1) / 2, (z0 + z1) / 2),
                    round(x1 - x0, 4),
                    round(z1 - z0, 4),
                    asset,
                    planting=PLANTING_ASSET,
                )
            )
    return tuple(beds)


def pool_palms() -> tuple[Tree, ...]:
    """Four date palms in the paving by the pool's corners, a metre out from its rim, as palms
    and sour oranges stand before the pool at Shiraz's Narenjestan-e Qavam."""
    rim_x0, rim_z0, rim_x1, rim_z1 = POOL.footprint.bounds
    out = []
    for z in (rim_z0 + 1.0, rim_z1 - 1.0):
        for x in (rim_x0 - 1.0, rim_x1 + 1.0):
            out.append(tree_at(PALMS[len(out) % VARIANTS], (round(x, 4), round(z, 4))))
    return tuple(out)


def render_pool_tiles(px_per_m: int = 512, tile: float = 0.125, seed: int = 9) -> Image.Image:
    """A metre of the glazed tiles lining a pool, repeating: turquoise squares, each glazed a
    little differently and paler at its middle, set in pale grout."""
    rng = np.random.default_rng(seed)
    n = round(1 / tile)
    px = px_per_m // n
    base = np.array(hex_to_rgb("#24807e"), float)
    out = np.zeros((px_per_m, px_per_m, 3))
    yy, xx = np.mgrid[0:px, 0:px] / (px - 1) - 0.5
    middle = 1 + 0.12 * (1 - 4 * (xx**2 + yy**2))  # a glaze pools pale at the middle
    for i in range(n):
        for j in range(n):
            c = base * rng.uniform(0.85, 1.12) + rng.normal(0, 6, 3)
            out[i * px : (i + 1) * px, j * px : (j + 1) * px] = c[None, None, :] * middle[..., None]
    grout = np.array(hex_to_rgb("#d9d3c5"), float)
    g = max(2, px // 20)
    lines = (np.arange(px_per_m) % px < g // 2) | (np.arange(px_per_m) % px >= px - (g - g // 2))
    out[lines, :] = grout
    out[:, lines] = grout
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def courtyard() -> Layout:
    half = COURT_LENGTH / 2
    floor = ((COURT_X0, -half), (COURT_X1, -half), (COURT_X1, half), (COURT_X0, half))
    room = Room(
        "court",
        floor,
        COURT_HEIGHT,
        materials={"floor": "stone", "walls": "stone", "ceiling": "plaster", "columns": "stone"},
        open_to_sky=True,
        wall_texture=COURT_FACADE_ASSET,
        daylight=2.5,  # open sky all round
    )
    cx = COURT_CX
    return Layout(
        id="courtyard",
        name="The Courtyard",
        rooms=(room,),
        pools=(POOL,),
        beds=(beds := courtyard_beds()),
        trees=(trees := (*bed_trees(beds), *pool_palms())),
        birds=court_birds(beds, trees, POOL, Planting(beds[0].width, beds[0].length)),
        views=(
            View("pool", "Pool", (cx, 1.6, -half + 2.0), (cx, 1.0, 8.0)),
            View("garden", "Garden", (COURT_X1 - 1.2, 1.6, half - 1.2), (cx - 2.0, 0.6, 0.0)),
            View("arcades", "Arcades", (cx + 4.0, 1.6, 0.0), (COURT_X0, 3.5, 3.0)),
            View("sky", "Look up", (cx - 3.0, 1.6, -3.0), (cx - 3.5, 8.0, 0.0)),
        ),
    )


# --------------------------------------------------------------------------- façade


@dataclass(frozen=True)
class FacadeDesign:
    """One bay of the arcaded walls: a tall arch below, a smaller one above (metres)."""

    bay: float = FACADE_BAY
    height: float = COURT_HEIGHT
    dado: float = 0.6  # plain stone at the foot of the wall
    lower_width: float = 2.3
    lower_spring: float = 2.7
    upper_width: float = 1.5
    upper_spring: float = 5.4
    band: tuple[float, float] = (4.75, 5.0)  # tile band between the storeys
    cornice: float = 0.3  # tile band along the top
    frame: float = 0.18  # the tile frame round each arch's rectangle (alfiz)
    recess: float = 0.4  # how deep the arches are set back behind the wall face
    px_per_m: int = 128

    @property
    def size_px(self) -> tuple[int, int]:
        return round(self.bay * self.px_per_m), round(self.height * self.px_per_m)


BRICK = "#c7ae8c"  # buff brick of the wall face
STONE = "#b3a084"
RECESS = "#3a2a22"  # the shadow inside an arch, painted (for renderers that see it flat)
RECESS_BACK = "#a8916f"  # the recess's back wall itself, unlit: the brick in shade's colour
FRAME = "#2f5d9e"  # cobalt tile frames and bands


def render_facade(
    design: FacadeDesign = FacadeDesign(), supersample: int = 2, painted: bool = True
) -> Image.Image:
    """One bay as an RGB image, the wall's foot at the bottom; it repeats left to right.

    ``painted``: the recesses painted in shadow, for renderers that draw the wall flat.
    Without it they carry the back wall's own colour, for renderers that light the depth
    themselves (with ``render_facade_recess``'s mask and the design's ``recess``)."""
    d = design
    w, h = d.size_px
    s = d.px_per_m * supersample
    img = Image.new("RGB", (w * supersample, h * supersample), BRICK)
    draw = ImageDraw.Draw(img)
    cx = d.bay / 2

    def y(v: float) -> float:  # wall height (m, up) to image row (down)
        return (d.height - v) * s

    def rect(x0: float, v0: float, x1: float, v1: float, fill: str) -> None:
        # Up to and including the far edge's pixel, so bands run on into the next bay.
        draw.rectangle([x0 * s, y(v1), x1 * s, y(v0)], fill=fill)

    def arch(width: float, foot: float, spring: float, fill: str) -> None:
        """A two-centred pointed arch standing on ``foot``, springing at ``spring``."""
        half = width / 2
        top = [(cx + x, spring + arch_rise(width, x)) for x in np.linspace(-half, half, 64)]
        pts = [(cx - half, foot), *top, (cx + half, foot)]
        draw.polygon([(x * s, y(v)) for x, v in pts], fill=fill)

    tile = render_tile(TileDesign("4.8.8", 62, "qajar-rose", period=0.6, px_per_m=s))

    def tiled(x0: float, v0: float, x1: float, v1: float) -> None:
        """Fill a rectangle with tilework, a star centred on the bay so the bay stays
        mirror-symmetric."""
        box = (round(x0 * s), round(y(v1)), round(x1 * s), round(y(v0)))
        bw, bh = box[2] - box[0], box[3] - box[1]
        reps = (bw // tile.width + 3, bh // tile.height + 2)
        sheet = Image.new("RGB", (reps[0] * tile.width, reps[1] * tile.height))
        for i in range(reps[0]):
            for j in range(reps[1]):
                sheet.paste(tile, (i * tile.width, j * tile.height))
        # The tile has a star at its corner; shift so a corner falls on the bay's centre.
        shift = (tile.width - (round(cx * s) - box[0]) % tile.width) % tile.width
        img.paste(sheet.crop((shift, 0, shift + bw, bh)), box[:2])

    rect(0, 0, d.bay, d.dado, STONE)

    for width, spring, v0, v1 in (
        (d.lower_width, d.lower_spring, d.dado, d.band[0] - 0.15),
        (d.upper_width, d.upper_spring, d.band[1] + 0.15, d.height - d.cornice - 0.15),
    ):
        apex = spring + arch_rise(width, 0.0)
        half = width / 2 + 0.25
        # Tiled spandrels inside a cobalt frame, then the arch cut into them.
        top = min(apex + 0.25, v1)
        rect(cx - half - d.frame, v0, cx + half + d.frame, top + d.frame, FRAME)
        tiled(cx - half, v0, cx + half, top)
        foot = 0.0 if v0 <= d.dado else v0  # the lower arch opens down to the paving
        arch(width, foot, spring, FRAME)
        # Inside a thin cobalt edge.
        arch(width - ARCH_EDGE, foot, spring, RECESS if painted else RECESS_BACK)

    rect(0, d.band[0], d.bay, d.band[1], FRAME)
    rect(0, d.height - d.cornice, d.bay, d.height, FRAME)

    img = img.resize((w, h), Image.Resampling.LANCZOS)
    return _recess_light(img) if painted else img


ARCH_EDGE = 0.16  # the cobalt edge round each arch's opening, both sides together


def arch_openings(design: FacadeDesign = FacadeDesign()) -> list[list[tuple[float, float]]]:
    """The bay's recessed arch openings (inside their cobalt edge), as outlines in metres
    (along the bay, up the wall), lower arch first."""
    d = design
    cx = d.bay / 2
    out = []
    for width, spring, v0 in (
        (d.lower_width, d.lower_spring, d.dado),
        (d.upper_width, d.upper_spring, d.band[1] + 0.15),
    ):
        foot = 0.0 if v0 <= d.dado else v0
        half = (width - ARCH_EDGE) / 2
        top = [
            (cx + x, spring + arch_rise(width - ARCH_EDGE, x)) for x in np.linspace(-half, half, 64)
        ]
        out.append([(cx - half, foot), *top, (cx + half, foot)])
    return out


def render_facade_recess(design: FacadeDesign = FacadeDesign()) -> Image.Image:
    """The bay's recess mask, aligned with ``render_facade``: white inside the arch openings
    (set back ``design.recess`` behind the wall face), black on the face. A renderer lights
    the recesses from it: a point on a recess's back is in sun where its ray toward the sun,
    carried forward to the face, lands inside an opening; and the eye, looking in, sees the
    back where its ray, carried back the same depth, still lands inside, else a side wall."""
    d = design
    w, h = d.size_px
    s = d.px_per_m * 2
    img = Image.new("L", (w * 2, h * 2), 0)
    draw = ImageDraw.Draw(img)
    for outline in arch_openings(d):
        draw.polygon([(x * s, (d.height - v) * s) for x, v in outline], fill=255)
    return img.resize((w, h), Image.Resampling.LANCZOS)


def _recess_light(img: Image.Image) -> Image.Image:
    """Lighten the recesses a little toward their foot, where light from the court
    reaches in, so they read as deep rather than flat."""
    a = np.asarray(img).astype(np.float64)
    recess = np.all(np.abs(a - np.array(hex_to_rgb(RECESS))) < 6, axis=-1)
    rows = np.linspace(0.0, 1.0, a.shape[0])[:, None]  # 0 at the top, 1 at the foot
    a[recess] *= (1.0 + 0.6 * rows**2 * np.ones(a.shape[:2]))[recess][:, None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
