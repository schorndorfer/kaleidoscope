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
vestibule's east wall into the cold hall (sarbineh), where bathers undressed and rested: a
square room under a dome with an open eye at its crown, glazed, and a pool in the middle
(real ones are often octagonal, their domes on squinches; ours is square, on the core's
pendentives). From there the way to the hot hall bends, as Persian baths' entrances do, to
keep the heat in and the view out: a narrow passage (dalan) leaves the cold hall's east wall
at its south end, runs north, and turns east into the hot hall, so neither the stair nor the
cold hall looks into it.
"""

from __future__ import annotations

import math
from dataclasses import replace

from PIL import Image, ImageDraw

from persian_light.core.bays import BayGrid, arch_rise
from persian_light.core.dome import Dome
from persian_light.core.layout import (
    Lamp,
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
from persian_light.persia import hammam_wall, lamps
from persian_light.persia.windows import ArchWindow

LEVEL = -3.0  # the hammam's floor, below the ground
BAY = 3.6
STAIR_WIDTH = 1.8
STAIR_LENGTH = 7.2
STAIR = Stair(foot=1, rise=-LEVEL, risers=17)  # the foot is the east wall: 176 mm risers
# The doors: low and narrow, to keep the heat in.
DOOR_WIDTH, DOOR_HEIGHT = 1.3, 1.85  # to the springing; the apex is 2.72 m
DOOR_APEX = ArchWindow(0.0, 0.0, DOOR_WIDTH, DOOR_HEIGHT).apex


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
# The cold hall: 6 m square, its walls' arches springing at 2.6 m, a low drum, a hemispherical
# dome with an eye 1.8 m across at the crown; the passage beyond it 1.4 m wide.
COLD_HALF = 3.0
COLD_DOME_ASSET = "hammam-sarbineh-dome"
COLD_GLASS = "hammam-sarbineh-oculus"
COLD_OCULUS_R = 0.9  # 1.8 m across: a quarter of the span, a usual lantern; 0.9 m was too dark
PASSAGE_WIDTH = 1.4
WALL = 0.6  # between its rooms: each door a passage this deep (pl-se8)
PASSAGE_ASSET = "hammam-passage"  # the lining of each door through it
COLD_APART = 1.5  # the cold hall's lamps, either side of its pool, across the way in
PASSAGE_HEIGHT = 3.0  # above the doors' arches (2.72 m to the apex)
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


def _door_at(room: Room, wall: int, p: Plan) -> tuple[tuple[float, float], ...]:
    """A hammam doorway in ``room``'s wall ``wall``, centred on plan point ``p`` (on it)."""
    plane = room.wall_plane(wall)
    x, _ = plane.to_wall((p[0], room.level, p[1]))
    return door(round(x, 6))


def _through(a: Room, b: Room, z: float) -> Room:
    """The door from ``a`` east to ``b`` through the WALL between them, at ``z``, as a room of
    its own: as wide as the door and as deep as the wall. Its sides and arch are a mesh
    (PASSAGE_ASSET, dome_wall.passage_mesh)."""
    x0, x1 = a.polygon.bounds[2], b.polygon.bounds[0]
    r = DOOR_WIDTH / 2
    name = f"{a.id}-{b.id}"
    way = Room(
        name,
        ((x0, z - r), (x1, z - r), (x1, z + r), (x0, z + r)),
        DOOR_APEX,
        level=LEVEL,
        shell=True,
        materials={"floor": "stone", "walls": "plaster", "ceiling": "plaster", "columns": "stone"},
        daylight=(a.daylight + b.daylight) / 2,
    )
    return replace(
        way,
        openings={
            3: (Opening(f"{name}-in", "door", (door(0.0),), to=a.id),),
            1: (Opening(f"{name}-out", "door", (door(0.0),), to=b.id),),
        },
    )


def chain_to_arch(grid: BayGrid) -> float:
    """From a flame hung at the crown of an arch between bays up to its underside."""
    return grid.spring + arch_rise(BAY, 0.0) - grid.rib_depth - lamps.FLAME_HEIGHT


def eye(radius: float, sides: int = 24) -> tuple[Plan, ...]:
    """A round oculus as a polygon round the origin."""
    return tuple(
        (
            round(radius * math.cos(2 * math.pi * k / sides), 6),
            round(radius * math.sin(2 * math.pi * k / sides), 6),
        )
        for k in range(sides)
    )


def hammam(entry_x: float, axis_z: float, door_to: str) -> Layout:
    """The stair, the cold hall, the bent passage and the hot hall, the stair's top door at
    ``(entry_x, axis_z)`` in a wall running north–south (the vestibule's east wall), leading
    back into room ``door_to``. Walls of a rectangular room: 0 south, 1 east, 2 north, 3 west."""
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
            1: (Opening("stair-down", "door", (door(0.0),), to="stair-sarbineh"),),
            3: (Opening("stair-up", "door", (door(0.0, STAIR.rise),), to=door_to),),
        },
        daylight=0.12,  # what comes down from the vestibule and up from the hall
    )

    # The cold hall, on the stair's axis: a dome over a square, an eye at its crown.
    cx0, cx1 = sx1 + WALL, sx1 + WALL + 2 * COLD_HALF
    cz0, cz1 = axis_z - COLD_HALF, axis_z + COLD_HALF
    cold_dome = Dome(
        center=((cx0 + cx1) / 2, axis_z),
        half=COLD_HALF,
        spring=2.6,
        drum_height=0.6,
        windows=(),
        oculus=COLD_OCULUS_R,
    )
    cold = Room(
        "sarbineh",
        ((cx0, cz0), (cx1, cz0), (cx1, cz1), (cx0, cz1)),
        cold_dome.crown,
        level=LEVEL,
        dome=cold_dome,
        skylight=Skylight(
            COLD_GLASS,
            cold_dome.oculus_rim,
            (
                tuple(
                    (round(cold_dome.center[0] + x, 6), round(axis_z + z, 6))
                    for x, z in eye(COLD_OCULUS_R)
                ),
            ),
            (COLD_GLASS,),
        ),
        materials={"floor": "stone", "walls": "plaster", "ceiling": "plaster", "columns": "stone"},
        wall_texture=hammam_wall.COLD_ASSET,
        # One eye for 36 m² (the hot hall has nine), far dimmer than the stair. The viewers set
        # their exposure from this (1/√daylight): at 0.2 the room read black, at 0.07 still
        # nearly so (the web's settled frame averaging 4.6 of 255).
        daylight=0.02,
    )

    # The bent passage: north–south along the cold hall's east wall, entered at its south end
    # from the cold hall, left at its north end into the hot hall.
    px0, px1 = cx1 + WALL, cx1 + WALL + PASSAGE_WIDTH
    enter_z = cz0 + 1.2
    leave_z = axis_z + BAY  # the hot hall's middle row
    pz0, pz1 = cz0 + 0.4, leave_z + 1.0
    passage = Room(
        "dalan",
        ((px0, pz0), (px1, pz0), (px1, pz1), (px0, pz1)),
        PASSAGE_HEIGHT,
        level=LEVEL,
        materials={"floor": "stone", "walls": "plaster", "ceiling": "plaster", "columns": "stone"},
        daylight=0.03,  # no eye of its own: what comes through its two doors
    )
    cold = replace(
        cold,
        openings={
            3: (
                Opening(
                    "sarbineh-west",
                    "door",
                    (_door_at(cold, 3, (cx0, axis_z)),),
                    to="stair-sarbineh",
                ),
            ),
            1: (
                Opening(
                    "sarbineh-east",
                    "door",
                    (_door_at(cold, 1, (cx1, enter_z)),),
                    to="sarbineh-dalan",
                ),
            ),
        },
    )
    passage = replace(
        passage,
        openings={
            3: (
                Opening(
                    "dalan-in", "door", (_door_at(passage, 3, (px0, enter_z)),), to="sarbineh-dalan"
                ),
            ),
            1: (
                Opening(
                    "dalan-out", "door", (_door_at(passage, 1, (px1, leave_z)),), to="dalan-hammam"
                ),
            ),
        },
    )
    # The cold hall's pool, in the middle under the eye.
    cold_pool = Pool(
        cold_dome.center, 1.6, 1.6, water_level=0.2, rim_width=0.3, rim_height=0.3, base=LEVEL
    )

    # The hot hall: its first row of bays is on the stair's axis, beyond the passage.
    hx0, hz0 = px1 + WALL, axis_z - BAY / 2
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
        openings={},
        skylight=Skylight(OCULI_GLASS, grid.crown(), oculi, (OCULI_GLASS,)),
        materials={"floor": "stone", "walls": "plaster", "ceiling": "plaster", "columns": "stone"},
        wall_texture=hammam_wall.HOT_ASSET,
        daylight=0.25,
        # Godot's beams (its fog): through stars 0.64 m across they were faint beside the web's,
        # and the owner liked this room for its "great shafts of smoky light" (pl-g4d).
        haze=3.0,
    )

    # The qanat's water: a channel from the north wall down the central aisle to the pool.
    pool = Pool((cx, cz), 1.4, 1.4, water_level=0.2, rim_width=0.3, rim_height=0.3, base=LEVEL)
    rim = 0.15
    north = cz + pool.length / 2 + pool.rim_width  # the pool's rim, outside
    hall = replace(
        hall,
        openings={
            3: (
                Opening(
                    "hammam-door", "door", (_door_at(hall, 3, (hx0, leave_z)),), to="dalan-hammam"
                ),
            )
        },
    )
    channel = Pool(
        (cx, (north + hz1) / 2),
        0.4,
        hz1 - north - 2 * rim,
        water_level=0.2,
        rim_width=rim,
        rim_height=0.3,
        base=LEVEL,
    )
    eye_y = 1.6 + LEVEL
    ways = (
        _through(stair, cold, axis_z),
        _through(cold, passage, enter_z),
        _through(passage, hall, leave_z),
    )
    flame = LEVEL + lamps.FLAME_HEIGHT
    ccx = cold_dome.center[0]
    cold_lamps = tuple(Lamp((ccx, flame, axis_z + s * COLD_APART), cold.id) for s in (-1, 1))
    # Hot: on the four arches round the middle bay, clear of every oculus.
    hot_lamps = tuple(
        Lamp((cx + dx, flame, cz + dz), hall.id)
        for dx, dz in ((-BAY / 2, 0), (BAY / 2, 0), (0, -BAY / 2), (0, BAY / 2))
    )
    return Layout(
        id="hammam",
        name="Hammam",
        rooms=(stair, cold, passage, hall, *ways),
        lamps=(*cold_lamps, *hot_lamps),
        objects=(
            *(
                PlacedMesh(PASSAGE_ASSET, (w.polygon.bounds[2], LEVEL, w.polygon.centroid.y), -90.0)
                for w in ways
            ),
            *(PlacedMesh(lamps.HAMMAM_COLD_ASSET, lamp.flame) for lamp in cold_lamps),
            *(PlacedMesh(lamps.HAMMAM_HOT_ASSET, lamp.flame) for lamp in hot_lamps),
            # Its soffit stays on from above: the steps are in the same mesh.
            PlacedMesh(STAIR_ASSET, (0.0, 0.0, 0.0), roof=("",), cutaway=False),
            PlacedMesh(COLD_DOME_ASSET, (0.0, LEVEL, 0.0), roof=("",)),
            PlacedMesh(HAMMAM_VAULTS_ASSET, (0.0, LEVEL, 0.0), roof=("",)),
        ),
        pools=(cold_pool, pool, channel),
        sounds=(SoundSource("qanat-water", (cx, LEVEL + 0.3, hz1 - 0.3), "water"),),
        views=(
            View(
                "sarbineh",
                "Cold hall",
                # Just in from the stair's door, across the pool to the passage's door.
                (cx0 + 0.7, eye_y, axis_z - 0.6),
                (cx1, LEVEL + 1.3, axis_z - 1.2),
            ),
            View(
                "hammam", "Hammam", (hx0 + 1.0, eye_y, hz0 + 0.9), (cx + 2.0, LEVEL + 2.4, cz + 2.4)
            ),
            View("oculi", "Oculi", (cx, eye_y, hz0 + 2.4), (cx, LEVEL + grid.crown(), cz)),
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
