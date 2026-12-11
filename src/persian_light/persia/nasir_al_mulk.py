"""The connected spaces: vestibule, courtyard and Glass Hall, walked in that order.

Persian buildings rarely open straight onto their courts. You enter through a *dehliz*, a
small, low, dim vestibule, and step from it into the court's light; the contrast makes the
court feel larger and brighter than it is (compression, then release). Here the vestibule
sits north of the courtyard on its long axis, so the first thing you see from its doorway
is the pool running away from you. Its doorway faces south: in winter the low sun comes
straight through it and lays one bright patch on the vestibule floor.

From the court, the middle orosi door of the Glass Hall stands open: you cross from
sunlight into coloured light. The court's west wall is the hall's glass wall seen from
outside, so it carries the hall's openings (mirrored, since that wall runs the other
way) and no arcade.

Opposite the vestibule, south of the court on the same axis, is a dome chamber: a
square room whose dome stands on pendentives and a drum of sixteen stained-glass windows,
so its light comes from high up and moves round the walls (and, when the sun is high
enough, across the floor) through the day.

East of the court, across the pool from the hall's open orosi, an *iwan* opens off the
court: a vaulted hall open at one end, closed at the back by the muqarnas hood, its arch
framed by a tall pishtaq that stands proud of the arcades and rises above them. It faces
west, so the morning belongs to the hall and the afternoon sun goes deep into the iwan;
the rest of the day the hood is lit by the sunlit court, and its cells step from bright
at their lips to dark in their pockets.

From the vestibule a low door in its east wall opens on a stair going down, 3 m under the
ground, into a hammam lit only by the star-shaped oculi in its vaults (``persia.hammam``):
the darkest of the spaces, and the one whose light moves most.

Each space keeps its own light level (``Room.daylight``), so the viewer can adapt its
exposure as you walk from one to the next, as eyes do.
"""

from __future__ import annotations

from dataclasses import replace

from persian_light.core.dome import Dome
from persian_light.core.layout import Lamp, Layout, Opening, PlacedMesh, Room, Solid, View, mirrored
from persian_light.persia import lamps, vestibule_wall
from persian_light.persia.courtyard import (
    COURT_CX,
    COURT_LENGTH,
    COURT_X1,
    FACADE_BAY,
    courtyard,
)
from persian_light.persia.dome import drum_windows
from persian_light.persia.dome_wall import ASSET as DOME_WALL_ASSET
from persian_light.persia.dome_wall import BASE_ASSET, PASSAGE_ASSET
from persian_light.persia.glass_hall import HALL_NICHE, glass_hall, niche_opening
from persian_light.persia.hammam import door as hammam_door
from persian_light.persia.hammam import hammam
from persian_light.persia.iwan import IwanSpec, arch_outline, dims
from persian_light.persia.windows import ArchWindow

VESTIBULE_WIDTH = 6.0  # east–west
VESTIBULE_DEPTH = 6.0  # north–south
VESTIBULE_HEIGHT = 4.5
# A wall's thickness stands between the court and the rooms north and south of it, their doors
# short passages (pl-g4d).
COURT_WALL = 0.6
# The doorway into the court: the court façade's lower arch (see courtyard.FacadeDesign),
# opened up, so the painted recess becomes a real door.
VESTIBULE_DOOR = ArchWindow(center_x=0.0, bottom=0.0, width=2.14, spring=2.7)

COURT_SOUTH, COURT_EAST, COURT_NORTH, COURT_WEST = 0, 1, 2, 3  # the court's walls
HALL_EAST = 1
VESTIBULE_SOUTH = 0
VESTIBULE_EAST = 1
DOME_NORTH = 2

# The dome chamber: 10 m square, south of the court on its axis. Walls spring their arches
# at 4 m; pendentives carry the drum from 9 m, windows round it, the dome to 16.4 m.
DOME_HALF = 5.0
DOME = Dome(
    center=(COURT_CX, -COURT_LENGTH / 2 - COURT_WALL - DOME_HALF),
    half=DOME_HALF,
    spring=4.0,
    drum_height=2.4,
    windows=drum_windows(DOME_HALF),
)
DOME_ASSET = "dome-chamber"

# The iwan: on the court's east wall, on its cross axis, opening west. It is built round
# the hall's muqarnas hood, and its pishtaq is two façade bays wide, so the arcade's bays
# either side of it stay whole.
IWAN = IwanSpec(HALL_NICHE, frame=FACADE_BAY - HALL_NICHE.radius)
IWAN_ASSET = "muqarnas-iwan"
HOOD_ASSET = "muqarnas-niche"
# The hood's origin (the iwan mesh's too), turned so the iwan opens toward −x: the iwan's
# façade plane (``depth`` in front of the hood) is the court's east wall, and the pishtaq
# stands its thickness proud of it, into the court.
IWAN_AT = (COURT_X1 + IWAN.depth, 0.0, 0.0)
IWAN_TURN = 90.0
IWAN_EAST, IWAN_WEST = 1, 3  # the iwan room's walls: the hood's mouth, the arch

# The hammam: east of the vestibule, its stair on the axis of its first row of bays and from the
# middle of the vestibule's wall, which keeps it clear of the court's north wall.
HAMMAM_AXIS = COURT_LENGTH / 2 + COURT_WALL + VESTIBULE_DEPTH / 2


def _arch(window: ArchWindow) -> tuple[tuple[float, float], ...]:
    return tuple((round(float(x), 6), round(float(y), 6)) for x, y in window.outline())


def nasir_al_mulk(
    glass_ids: tuple[str, ...],
    carpet_ids: tuple[str, str, str] | None = None,
    dome_glass: tuple[str, ...] = (),
) -> Layout:
    hall_layout = glass_hall(glass_ids, carpet_ids, door_to="court")
    court_layout = courtyard()
    hall = hall_layout.room("hall")
    court = court_layout.room("court")

    # The court's west wall shows the hall's glass from outside, and the open orosi door.
    west: list[Opening] = []
    for o in hall.openings[HALL_EAST]:
        if o.kind == "window":
            west.append(mirrored(o, "opening", "court-west-glass"))
        elif o.kind == "door":
            west.append(mirrored(o, "door", "court-west-door", to="hall"))

    north = Opening("court-north-door", "door", (_arch(VESTIBULE_DOOR),), to="vestibule-passage")
    south = Opening("court-south-door", "door", (_arch(VESTIBULE_DOOR),), to="dome-passage")
    # The iwan's arch, in the east wall's coordinates (x along world +z; the hood's plan x
    # runs along world −z once turned).
    east = Opening(
        "court-east-iwan",
        "door",
        (tuple((round(-x, 6), round(z, 6)) for x, z in arch_outline(IWAN)[::-1]),),
        to="iwan",
    )
    court = replace(
        court,
        openings={
            COURT_WEST: tuple(west),
            COURT_NORTH: (north,),
            COURT_SOUTH: (south,),
            COURT_EAST: (east,),
        },
        plain_walls=(COURT_WEST,),  # brick round the orosi, as at Nasir al-Mulk
    )
    iwan = _iwan_room(east)

    z0 = COURT_LENGTH / 2 + COURT_WALL
    x0, x1 = COURT_CX - VESTIBULE_WIDTH / 2, COURT_CX + VESTIBULE_WIDTH / 2
    # The east wall's x runs along +z from its middle.
    down = hammam_door(HAMMAM_AXIS - (z0 + VESTIBULE_DEPTH / 2))
    vestibule = Room(
        "vestibule",
        ((x0, z0), (x1, z0), (x1, z0 + VESTIBULE_DEPTH), (x0, z0 + VESTIBULE_DEPTH)),
        VESTIBULE_HEIGHT,
        openings={
            VESTIBULE_SOUTH: (mirrored(north, "door", "vestibule-door", to="vestibule-passage"),),
            VESTIBULE_EAST: (Opening("vestibule-hammam", "door", (down,), to="stair"),),
        },
        wall_texture=vestibule_wall.ASSET,
        daylight=0.15,  # light only from the doorway
    )
    vestibule_lamp = Lamp((COURT_CX, lamps.VESTIBULE_FLAME, z0 + VESTIBULE_DEPTH / 2), vestibule.id)
    baths = hammam(x1, HAMMAM_AXIS, door_to="vestibule")

    dx, dz = DOME.center
    dome = Room(
        "dome",
        (
            (dx - DOME_HALF, dz - DOME_HALF),
            (dx + DOME_HALF, dz - DOME_HALF),
            (dx + DOME_HALF, dz + DOME_HALF),
            (dx - DOME_HALF, dz + DOME_HALF),
        ),
        DOME.crown,
        openings={DOME_NORTH: (mirrored(south, "door", "dome-door", to="dome-passage"),)},
        dome=DOME,
        dome_glass=dome_glass,
        wall_texture=DOME_WALL_ASSET,
        # Its baked light is about the hall's, but with small pools of sun where the hall has
        # great ones, the eyes open wider here.
        daylight=0.3,
        haze=8.0,  # its beams are thin, deep blue and far overhead
    )
    dome_lamps = lamps.dome_lamps(DOME, dome.id)
    passages = (
        _passage("vestibule", north, north=True),
        _passage("dome", south, north=False),
    )

    zv = z0 + VESTIBULE_DEPTH - 1.2
    return Layout(
        id="nasir-al-mulk",
        name="Nasir al-Mulk",
        rooms=(vestibule, *baths.rooms, court, iwan, hall, dome, *passages),
        objects=(
            *hall_layout.objects,
            PlacedMesh(DOME_ASSET, (0.0, 0.0, 0.0), roof=("", "dome")),
            PlacedMesh(BASE_ASSET, (dx, 0.0, dz), roof=("",)),
            PlacedMesh(PASSAGE_ASSET, (dx, 0.0, dz + DOME_HALF)),
            PlacedMesh(PASSAGE_ASSET, (COURT_CX, 0.0, z0), 180.0),
            PlacedMesh(lamps.VESTIBULE_ASSET, vestibule_lamp.flame),
            *(PlacedMesh(lamps.DOME_ASSET, lamp.flame) for lamp in dome_lamps),
            PlacedMesh(HOOD_ASSET, IWAN_AT, IWAN_TURN),
            PlacedMesh(IWAN_ASSET, IWAN_AT, IWAN_TURN, roof=("", "vault")),
            *baths.objects,
        ),
        obstacles=(*_pishtaq_wings(), *hall_layout.obstacles),
        solids=(_pishtaq(), _dome_front_wall()),
        carpets=hall_layout.carpets,
        pools=(*court_layout.pools, *baths.pools),
        beds=court_layout.beds,
        trees=court_layout.trees,
        birds=court_layout.birds,
        sounds=(*hall_layout.sounds, *baths.sounds),
        lamps=(*hall_layout.lamps, *dome_lamps, vestibule_lamp, *baths.lamps),
        views=(
            # The first view is where you start: in the dim vestibule, facing the court.
            View(
                "vestibule",
                "Vestibule",
                (COURT_CX, 1.6, zv),
                (COURT_CX, 1.3, COURT_LENGTH / 2 - 10.0),
            ),
            View("pool", "Pool", (COURT_CX, 1.6, COURT_LENGTH / 2 - 2.0), (COURT_CX, 1.0, -8.0)),
            *(v for v in court_layout.views if v.id == "garden"),
            View("orosi", "Orosi", (12.0, 1.6, 0.0), (6.5, 2.6, -3.0)),
            *(v for v in hall_layout.views if v.id in ("glass", "muqarnas", "vaults")),
            # From the south-east corner, toward where the morning light lands.
            # From the cross path, the pishtaq across the beds; then under the arch, the hood.
            View("iwan", "Iwan", (COURT_X1 - 8.0, 1.6, 0.0), (COURT_X1, 4.2, 0.0)),
            View(
                "hood",
                "Under the iwan",
                (COURT_X1 + 0.6, 1.6, 0.0),
                (IWAN_AT[0] + 0.8, 5.2, 0.0),
            ),
            # From the vestibule, down the stair; then in the hammam.
            View(
                "stair",
                "Down to the hammam",
                (x1 - 1.4, 1.6, HAMMAM_AXIS),
                (x1 + 8.0, -1.4, HAMMAM_AXIS),
            ),
            *baths.views,
            View("chamber", "Chamber", (dx + 3.6, 1.6, dz - 3.6), (dx - 3.0, 4.5, dz + 3.0)),
            View("dome", "Dome", (dx + 3.4, 1.6, dz + 3.4), (dx - 1.0, 8.5, dz - 1.0)),
        ),
    )


def _passage(room: str, court_door: Opening, north: bool) -> Room:
    """The way through the wall between the court and ``room``, north or south of it, as a room
    itself: as wide as the door and as deep as the wall. Its sides and arch are a mesh
    (dome_wall.passage_mesh)."""
    court = COURT_LENGTH / 2 * (1 if north else -1)
    z0, z1 = (court, court + COURT_WALL) if north else (court - COURT_WALL, court)
    r = VESTIBULE_DOOR.width / 2
    x0, x1 = COURT_CX - r, COURT_CX + r
    name = f"{room}-passage"
    in_, out = (2, 0) if north else (0, 2)  # its walls: 0 the south, 2 the north
    return Room(
        name,
        ((x0, z0), (x1, z0), (x1, z1), (x0, z1)),
        float(VESTIBULE_DOOR.apex),
        shell=True,
        openings={
            in_: (replace(court_door, id=f"{name}-in", to=room),),
            out: (mirrored(court_door, "door", f"{name}-court", to="court"),),
        },
        daylight=0.8,  # between the room's and the court's
    )


def _iwan_room(court_door: Opening) -> Room:
    """The iwan's floor, from the court's wall to the hood's mouth, as a room: its own
    light, a door (the arch) from the court, and the hood as a niche at the back. Its
    walls and vault are the iwan mesh."""
    x0, x1, r = COURT_X1, IWAN_AT[0], IWAN.half
    floor = ((x0, -r), (x1, -r), (x1, r), (x0, r))
    plain = Room("iwan", floor, dims(IWAN).roof, shell=True)
    hood = niche_opening("iwan-hood", IWAN.hood, plain.wall_plane(IWAN_EAST), IWAN_AT, IWAN_TURN)
    return replace(
        plain,
        openings={
            IWAN_WEST: (mirrored(court_door, "door", "iwan-door", to="court"),),
            IWAN_EAST: (hood,),
        },
        materials={
            "floor": "stone",
            "walls": "stone",
            "ceiling": "stone",
            "columns": "stone",
        },  # tile
        daylight=2.0,  # open to the bright court along one whole side, and shallow
    )


def _dome_front_wall() -> Solid:
    """The mass of the wall between the court and the dome chamber, for the shadow it casts."""
    z1 = -COURT_LENGTH / 2
    x0, x1 = COURT_CX - DOME_HALF, COURT_CX + DOME_HALF
    return Solid(x0, x1, 0.0, DOME.drum_foot, z1 - COURT_WALL, z1)


def _pishtaq() -> Solid:
    """The pishtaq's mass, for the shadow it casts: proud of the court's east wall, two bays
    wide, up to its top (above the court's walls)."""
    reach = IWAN.half + IWAN.frame
    return Solid(COURT_X1 - IWAN.pishtaq_thickness, COURT_X1, 0.0, dims(IWAN).top, -reach, reach)


def _pishtaq_wings() -> tuple[tuple[tuple[float, float], ...], ...]:
    """The pishtaq either side of the arch, standing proud of the court's east wall."""
    x0, x1 = COURT_X1 - IWAN.pishtaq_thickness, COURT_X1
    r, f = IWAN.half, IWAN.frame
    return tuple(((x0, z0), (x1, z0), (x1, z1), (x0, z1)) for z0, z1 in ((r, r + f), (-r - f, -r)))
