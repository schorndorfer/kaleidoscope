"""The hammam: a bath hall sunk below the ground, lit only through oculi in its vaults.

Persian bathhouses were built down into the ground, which kept their heat in winter and
their cool in summer, and they were entered by a stair and a door kept small for the same
reason. Their roofs rise only a little above the street, and the vaults are pierced with
small glazed openings: inside, the only daylight is what falls through them, a few bright
shapes moving slowly over the plaster, the columns and the water through the day.

This one is after the hot hall of the Vakil bath in Shiraz: a square hall of 3 × 3 vaulted
bays on four spiral-fluted stone columns, its plaster vaults each pierced at the crown by
an eight-pointed star of pale glass (larger and fewer than a real bath's, so each makes a
legible star of light). Water enters through the north wall in a stone channel down the
central aisle, as if from a qanat (the underground channel that brings water from the
foothills), and fills a pool under the middle oculus: our invention, not the Vakil bath's.
Dimensions are estimates; docs/references.md has what is sourced and what is ours.

It hangs off the vestibule: a straight flight goes down 3 m from a low door in the
vestibule's east wall, to a door in the hammam's west wall.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from persian_light.core.bays import BayGrid
from persian_light.core.layout import (
    Layout,
    Opening,
    PlacedMesh,
    Plan,
    Pool,
    Room,
    Skylight,
    SoundSource,
    Stair,
    View,
)
from persian_light.persia.windows import ArchWindow

LEVEL = -3.0  # the hammam's floor, below the ground
BAY = 3.6
STAIR_WIDTH = 1.8
STAIR_LENGTH = 7.2
STAIR = Stair(foot=1, rise=-LEVEL, risers=17)  # the foot is the east wall: 176 mm risers
# The doors: low and narrow, to keep the heat in.
DOOR_WIDTH, DOOR_HEIGHT = 1.3, 1.85  # to the springing; the apex is 2.72 m


def door(center_x: float, bottom: float = 0.0) -> tuple[tuple[float, float], ...]:
    """A hammam doorway's outline in a wall's coordinates."""
    arch = ArchWindow(center_x, bottom, DOOR_WIDTH, bottom + DOOR_HEIGHT)
    return tuple((round(float(x), 6), round(float(y), 6)) for x, y in arch.outline())


OCULUS_R = 0.32  # the star's points, from its centre
OCULUS_GLASS = ((236, 222, 168), (196, 226, 196), (200, 220, 236))  # gold, green, pale blue
HAMMAM_VAULTS_ASSET = "hammam-vaults"
HAMMAM_COLUMN_ASSET = "hammam-column"
STAIR_ASSET = "hammam-stair"
OCULI_GLASS = "hammam-oculi"
# Lime plaster, whitewashed: the light is the colour here. The columns are plain stone.
VAULT_COLORS = {"vault": "#e6dccb", "arch": "#d8ccb6", "soffit": "#cfc2aa"}
COLUMN_COLORS = {"shaft": "#d6ccba", "base": "#bfb29b", "capital": "#cbbfa8", "abacus": "#bfb29b"}


def oculus() -> tuple[Plan, ...]:
    """An eight-pointed star (two squares, turned 45° to each other) round the origin, its
    points along the axes and diagonals."""
    inner = OCULUS_R * math.cos(math.pi / 4) / math.cos(math.pi / 8)
    pts = []
    for k in range(16):
        r = OCULUS_R if k % 2 == 0 else inner
        t = k * math.pi / 8
        pts.append((round(r * math.cos(t), 6), round(r * math.sin(t), 6)))
    return tuple(pts)


def hammam(entry_x: float, axis_z: float, door_to: str) -> Layout:
    """The stair and the hall, the stair's top door at ``(entry_x, axis_z)`` in a wall
    running north–south (the vestibule's east wall), leading back into room ``door_to``."""
    sx0, sx1 = entry_x, entry_x + STAIR_LENGTH
    sz0, sz1 = axis_z - STAIR_WIDTH / 2, axis_z + STAIR_WIDTH / 2
    # Walls: south, east (the foot), north, west (the top, to the vestibule).
    stair = Room(
        "stair",
        ((sx0, sz0), (sx1, sz0), (sx1, sz1), (sx0, sz1)),
        STAIR.rise + STAIR.headroom,
        level=LEVEL,
        stair=STAIR,
        openings={
            1: (Opening("stair-down", "door", (door(0.0),), to="hammam"),),
            3: (Opening("stair-up", "door", (door(0.0, STAIR.rise),), to=door_to),),
        },
        daylight=0.12,  # what comes down from the vestibule and up from the hall
    )

    # The hall: its first row of bays is on the stair's axis.
    hx0, hz0 = sx1, axis_z - BAY / 2
    grid = BayGrid(
        xs=tuple(hx0 + BAY * i for i in range(4)),
        zs=tuple(hz0 + BAY * i for i in range(4)),
        spring=3.0,
    )
    hx1, hz1 = grid.xs[-1], grid.zs[-1]
    cx, cz = (hx0 + hx1) / 2, (hz0 + hz1) / 2
    star = oculus()
    crowns = [((x0 + x1) / 2, (z0 + z1) / 2) for x0, x1, z0, z1 in grid.bays()]
    oculi = tuple(tuple((round(x + px, 6), round(z + pz, 6)) for px, pz in star) for x, z in crowns)
    hall = Room(
        "hammam",
        ((hx0, hz0), (hx1, hz0), (hx1, hz1), (hx0, hz1)),
        grid.crown(),
        level=LEVEL,
        bays=grid,
        column_asset=HAMMAM_COLUMN_ASSET,
        # West wall: wall x runs along −z from the wall's middle.
        openings={3: (Opening("hammam-door", "door", (door(cz - axis_z),), to="stair"),)},
        skylight=Skylight(OCULI_GLASS, grid.crown(), oculi, (OCULI_GLASS,)),
        materials={"floor": "stone", "walls": "plaster", "ceiling": "plaster", "columns": "stone"},
        daylight=0.25,
    )

    # The qanat's water: a channel from the north wall down the central aisle to the pool.
    pool = Pool((cx, cz), 1.4, 1.4, water_level=0.2, rim_width=0.3, rim_height=0.3, base=LEVEL)
    rim = 0.15
    north = cz + pool.length / 2 + pool.rim_width  # the pool's rim, outside
    channel = Pool(
        (cx, (north + hz1) / 2),
        0.4,
        hz1 - north - 2 * rim,
        water_level=0.2,
        rim_width=rim,
        rim_height=0.3,
        base=LEVEL,
    )
    eye = 1.6 + LEVEL
    return Layout(
        id="hammam",
        name="Hammam",
        rooms=(stair, hall),
        objects=(
            PlacedMesh(STAIR_ASSET, (0.0, 0.0, 0.0)),
            PlacedMesh(HAMMAM_VAULTS_ASSET, (0.0, LEVEL, 0.0)),
        ),
        pools=(pool, channel),
        sounds=(SoundSource("qanat-water", (cx, LEVEL + 0.3, hz1 - 0.3), "water"),),
        views=(
            View(
                "hammam", "Hammam", (hx0 + 1.0, eye, hz0 + 0.9), (cx + 2.0, LEVEL + 2.4, cz + 2.4)
            ),
            View("oculi", "Oculi", (cx, eye, hz0 + 2.4), (cx, LEVEL + grid.crown(), cz)),
        ),
    )


def render_oculi(room: Room, px_per_m: float = 100.0, supersample: int = 4) -> Image.Image:
    """The skylight's glass over the room's bounds: each oculus a star of pale glass, clear
    everywhere else. Image up is plan +z, as a window's glass is seen from inside."""
    assert room.skylight is not None
    x0, z0, x1, z1 = room.polygon.bounds
    w, h = round((x1 - x0) * px_per_m), round((z1 - z0) * px_per_m)
    k = px_per_m * supersample
    image = Image.new("RGBA", (w * supersample, h * supersample), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for i, ring in enumerate(room.skylight.oculi):
        colour = OCULUS_GLASS[i % len(OCULUS_GLASS)]
        draw.polygon([((x - x0) * k, (z1 - z) * k) for x, z in ring], fill=(*colour, 255))
    return image.resize((w, h), Image.Resampling.LANCZOS)
