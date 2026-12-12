"""Room layouts: where the walls, openings, objects and walkable floor of a space are.

A layout is the plan of a space in world coordinates (metres, y up), authored as a map: x
east, z north. The renderers' right-handed frame has z south, so every export first carries
it there (``core.frame.to_engine``, pl-5xc); the renderers read that as JSON and build the
space from it. The architecture lives here.

Plan points are (x, z). Each room's floor outline is stored counter-clockwise when
plotted with x to the right and z up; walking along it, the room is on the left. Each
edge is a wall, and each wall gets a ``WallPlane`` whose origin is the wall's midpoint at
floor level, with ``u`` along the wall and ``v`` up, so its normal ``u × v`` points into
the room. Openings (windows, doors, niches) are polygons in those wall coordinates.

The walkable area is computed: each room's floor shrunk by a margin, plus a passage
through every door and the floor of every niche, minus columns and other obstacles.

Columns are also *occluders*: the renderers trace sunlight from each surface toward the
glass, and a column in the way casts a shadow in the coloured light.

A room can be open to the sky (a courtyard). Its open top is described like a window:
a horizontal plane at wall height whose "glass" is clear, so the renderers light it with
the same trace, and the walls' shadows on the paving come out exact. A roofed room can have
glass in its roof (a ``Skylight``): oculi through its vaults, lit the same way.

Rooms stand at their own ``level`` (floor height, y): a hammam is sunk below the ground. A
``Stair`` room climbs from one level to the next; a wall's coordinates are always measured
from its own room's floor.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from persian_light.core.bays import VAULT_SEGMENTS, BayGrid, arch_rise
from persian_light.core.dome import Dome
from persian_light.core.panels import GlassPanel

Vec3 = tuple[float, float, float]
Plan = tuple[float, float]
# "opening": a plain hole that shows another room's window from outside; it lets no light in.
OpeningKind = Literal["window", "door", "niche", "opening"]

# How close you may walk to a wall, in metres.
WALK_MARGIN = 0.4
COLUMN_RADIUS = 0.3
# How far a vaulted room's walls rise above the arches they meet the vaults along: the two
# are sampled at different points, and the overlap (hidden behind the vaults) closes the
# slit that would show between them.
VAULT_LAP = 0.05
# What each kind of surface is made of, for acoustics (see core.acoustics.MATERIALS).
DEFAULT_MATERIALS = {"floor": "stone", "walls": "plaster", "ceiling": "plaster", "columns": "stone"}


@dataclass(frozen=True)
class WallPlane:
    """Where a wall's 2D coordinates sit in the world.

    Wall point (x, y) is at ``origin + x·u + y·v``. ``u`` and ``v`` are orthonormal, with
    ``u`` running to the right as seen from inside the room and ``v`` up, so the normal
    ``u × v`` points into the room.
    """

    origin: Vec3
    u: Vec3
    v: Vec3

    @property
    def normal(self) -> Vec3:
        n = np.cross(self.u, self.v) + 0.0  # + 0.0 turns -0.0 into 0.0
        return (float(n[0]), float(n[1]), float(n[2]))

    def to_world(self, x: float, y: float) -> Vec3:
        p = np.asarray(self.origin) + x * np.asarray(self.u) + y * np.asarray(self.v)
        return (float(p[0]), float(p[1]), float(p[2]))

    def to_wall(self, p: Vec3) -> tuple[float, float]:
        d = np.asarray(p) - np.asarray(self.origin)
        return float(d @ np.asarray(self.u)), float(d @ np.asarray(self.v))


@dataclass(frozen=True)
class Opening:
    """A hole in a wall: one or more polygons in that wall's coordinates (a window's glass
    panel can hold several arches)."""

    id: str
    kind: OpeningKind
    outlines: tuple[tuple[tuple[float, float], ...], ...]
    glass: tuple[str, ...] = ()  # windows: glass asset ids, the first is the default
    panel: GlassPanel | None = None  # windows: the glass rectangle the textures cover
    to: str | None = None  # doors: the room on the other side
    depth: float = 0.0  # niches: how far the recess goes behind the wall
    shut: bool = False  # doors: closed for now (no way through, no light), to open in play

    @property
    def polygon(self) -> Polygon | MultiPolygon:
        return unary_union([Polygon(o) for o in self.outlines])


@dataclass(frozen=True)
class Stair:
    """A straight flight filling a rectangular room: its floor climbs ``rise`` from the wall
    ``foot`` to the wall opposite, between flat landings ``landing`` long at either end. The
    ceiling follows it, ``headroom`` above (its soffit is part of the stair's mesh)."""

    foot: int  # wall index at the bottom of the flight
    rise: float
    risers: int
    landing: float = 1.2
    headroom: float = 2.9


@dataclass(frozen=True)
class Skylight:
    """Glass in a roof: a horizontal plane ``height`` above the floor, glazed only where the
    ``oculi`` (plan polygons) open through the vaults. Renderers light it like a window; its
    glass texture covers the room's bounds and is clear outside the oculi."""

    id: str
    height: float
    oculi: tuple[tuple[Plan, ...], ...]
    glass: tuple[str, ...]


@dataclass(frozen=True)
class Room:
    id: str
    floor: tuple[Plan, ...]  # counter-clockwise outline (see module docstring)
    height: float  # flat-topped walls; with bays, the walls rise in arches to the vaults
    openings: dict[int, tuple[Opening, ...]] = field(default_factory=dict)  # by wall index
    bays: BayGrid | None = None  # vaulted bays; columns stand at the inner grid crossings
    column_asset: str | None = None  # mesh for those columns
    materials: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_MATERIALS))
    open_to_sky: bool = False  # a courtyard: no roof, sunlight through the open top
    polished_floor: bool = False  # the floor reflects the room
    wall_texture: str | None = None  # a texture asset for the walls, repeating in metres
    plain_walls: tuple[int, ...] = ()  # walls (by index) left without the wall texture
    dome: Dome | None = None  # a dome on pendentives (square rooms); walls end in arches
    dome_glass: tuple[str, ...] = ()  # glass asset ids for the drum's windows
    # Its walls and roof are a placed mesh (an iwan's vault and pishtaq): renderers draw only
    # its floor. The walls still hold its doors and niches.
    shell: bool = False
    level: float = 0.0  # floor height, m (y); a hammam is sunk below the ground
    stair: Stair | None = None  # the floor is a flight of steps up from ``level``
    skylight: Skylight | None = None  # glass oculi in the roof
    # How much daylight reaches the room besides direct sun, relative to a hall lit by a
    # wall of glass (1): a dark vestibule is well below it, an open court well above.
    daylight: float = 1.0
    # How brightly beams of sunlight show in the room's air, against other rooms' (1).
    haze: float = 1.0

    @property
    def ceiling(self) -> str:
        """What closes the room above: "vaults" (bays), "dome", "shell" (a placed mesh is
        its walls and roof), "stair" (the stair's mesh has its soffit), "open" (sky) or
        "flat"."""
        if self.shell:
            return "shell"
        if self.stair is not None:
            return "stair"
        if self.bays is not None:
            return "vaults"
        if self.dome is not None:
            return "dome"
        return "open" if self.open_to_sky else "flat"

    def __post_init__(self) -> None:
        if not Polygon(self.floor).exterior.is_ccw:
            raise ValueError(f"room {self.id!r}: floor outline must be counter-clockwise")
        if self.stair is not None and len(self.floor) != 4:
            raise ValueError(f"room {self.id!r}: a stair room must be a rectangle")

    def stair_frame(self) -> tuple[Plan, Plan, float]:
        """The flight's foot (the foot wall's midpoint), its unit direction up the flight,
        and its length, in plan."""
        assert self.stair is not None
        plane = self.wall_plane(self.stair.foot)
        n = plane.normal  # into the room: up the flight
        length = self.wall_length((self.stair.foot + 1) % 4)
        return (plane.origin[0], plane.origin[2]), (n[0], n[2]), length

    def stair_rise(self, s: float) -> float:
        """How far the walking line has climbed at distance ``s`` up the flight: flat on the
        landings, a straight ramp through the step nosings between."""
        assert self.stair is not None
        st = self.stair
        _, _, length = self.stair_frame()
        t = (s - st.landing) / (length - 2 * st.landing)
        return st.rise * min(max(t, 0.0), 1.0)

    def floor_at(self, x: float, z: float) -> float:
        """Height of the walking surface at plan point (x, z), m."""
        if self.stair is None:
            return self.level
        (fx, fz), (dx, dz), _ = self.stair_frame()
        return self.level + self.stair_rise((x - fx) * dx + (z - fz) * dz)

    @property
    def polygon(self) -> Polygon:
        return Polygon(self.floor)

    def walls(self) -> list[tuple[Plan, Plan]]:
        pts = self.floor
        return [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]

    def wall_plane(self, index: int) -> WallPlane:
        (ax, az), (bx, bz) = self.walls()[index]
        length = math.hypot(bx - ax, bz - az)
        u = ((bx - ax) / length, 0.0, (bz - az) / length)
        return WallPlane(origin=((ax + bx) / 2, self.level, (az + bz) / 2), u=u, v=(0.0, 1.0, 0.0))

    def sky(self) -> tuple[WallPlane, tuple[float, float, float, float]]:
        """The open top as a window: a horizontal plane at wall height, facing down into
        the room, and the rectangle (x0, x1, y0, y1) it opens over, in its coordinates
        (x along world x, y along world z, from the floor's centre)."""
        return self._roof_plane(self.height)

    def skylight_plane(self) -> tuple[WallPlane, tuple[float, float, float, float]]:
        """The skylight's glass as a window, as ``sky`` describes the open top."""
        assert self.skylight is not None
        return self._roof_plane(self.skylight.height)

    def _roof_plane(self, height: float) -> tuple[WallPlane, tuple[float, float, float, float]]:
        x0, z0, x1, z1 = self.polygon.bounds
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        # u × v = (1, 0, 0) × (0, 0, 1) = (0, −1, 0): down, into the room.
        plane = WallPlane(
            origin=(cx, self.level + height, cz), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0)
        )
        return plane, (x0 - cx, x1 - cx, z0 - cz, z1 - cz)

    def wall_length(self, index: int) -> float:
        (ax, az), (bx, bz) = self.walls()[index]
        return math.hypot(bx - ax, bz - az)

    def wall_outline(
        self, index: int, samples: int | None = None
    ) -> tuple[tuple[float, float], ...]:
        """The wall's shape in its own coordinates, counter-clockwise from bottom left.

        Without bays it's a rectangle up to ``height``. With bays, the top follows the
        pointed arch of each bay along the wall, up to where the vaults meet it (and
        ``VAULT_LAP`` beyond).
        """
        if samples is None:
            samples = VAULT_SEGMENTS if self.bays else 16
        half = self.wall_length(index) / 2
        if self.stair is not None:
            return self._stair_wall_outline(index, half)
        if self.dome is not None:
            # Up to the springing, then the pendentive sphere's semicircle over the wall,
            # raised a little: the wall and the pendentives are sampled at different points,
            # and the overlap (hidden behind the pendentive) closes the slit between them.
            n, lap = 4 * samples, 0.1
            top = [
                (half * math.cos(t), self.dome.wall_arch(half * math.cos(t)) + lap)
                for t in np.linspace(0, math.pi, n + 1)
            ]
            return ((-half, 0.0), (half, 0.0), *[(round(x, 6), round(y, 6)) for x, y in top])
        if self.bays is None:
            return ((-half, 0.0), (half, 0.0), (half, self.height), (-half, self.height))
        plane = self.wall_plane(index)
        (ax, az), (bx, bz) = self.walls()[index]
        lines = self.bays.xs if abs(az - bz) < 1e-9 else self.bays.zs  # grid lines crossing it
        cross = sorted(
            plane.to_wall((v, 0.0, az) if lines is self.bays.xs else (ax, 0.0, v))[0] for v in lines
        )
        top: list[tuple[float, float]] = []
        for w0, w1 in zip(cross[:-1], cross[1:], strict=True):
            mid, span = (w0 + w1) / 2, w1 - w0
            for x in np.linspace(w0, w1, samples + 1)[: -1 if w1 < cross[-1] else None]:
                rise = arch_rise(span, float(x) - mid)
                top.append((float(x), self.bays.spring + rise + VAULT_LAP))
        return ((-half, 0.0), (half, 0.0), *[(round(x, 6), round(y, 6)) for x, y in top[::-1]])

    def _stair_wall_outline(self, index: int, half: float) -> tuple[tuple[float, float], ...]:
        """A stair room's wall reaches ``headroom`` above the flight: the side walls slope
        with it, the end walls are as tall as the flight is there."""
        assert self.stair is not None
        plane = self.wall_plane(index)
        (fx, fz), (dx, dz), length = self.stair_frame()
        st = self.stair

        def s_at(x: float) -> float:
            p = plane.to_world(x, 0.0)
            return (p[0] - fx) * dx + (p[2] - fz) * dz

        xs = {-half, half}
        slope = plane.u[0] * dx + plane.u[2] * dz  # ds per metre along the wall
        if abs(slope) > 1e-9:
            for s in (st.landing, length - st.landing):
                x = (s - s_at(0.0)) / slope
                if -half < x < half:
                    xs.add(x)
        top = [(x, self.stair_rise(s_at(x)) + st.headroom) for x in sorted(xs, reverse=True)]
        return ((-half, 0.0), (half, 0.0), *[(round(x, 6), round(y, 6)) for x, y in top])


@dataclass(frozen=True)
class PlacedMesh:
    """A generated mesh asset placed in the world. ``rotation_y`` is in degrees."""

    asset: str
    position: Vec3
    rotation_y: float = 0.0
    # Its pieces in the space glTF that roof a room: textured parts by name, "" for the rest.
    roof: tuple[str, ...] = ()
    cutaway: bool = True  # whether the bird's-eye view takes that roof off


def placed_node(asset: str, count: int, part: str | None) -> str:
    """The space glTF's node for a piece of an asset's ``count``-th placement."""
    return asset + (f"#{count}" if count > 1 else "") + (f"/{part}" if part else "")


@dataclass(frozen=True)
class Column:
    """A round column standing on the floor, as a vertical cylinder (metres)."""

    center: Plan
    radius: float  # the widest point: renderers block light with a cylinder this size
    height: float
    asset: str | None = None  # a generated column mesh to draw; a plain cylinder if None
    material: str = "stone"  # for acoustics
    base: float = 0.0  # the floor it stands on, m (y)

    @property
    def footprint(self) -> Polygon:
        return Point(self.center).buffer(self.radius, quad_segs=16)


@dataclass(frozen=True)
class Carpet:
    """A carpet lying on the floor: ``width`` along x, ``length`` along z (metres)."""

    center: Plan
    width: float
    length: float
    asset: str  # a carpet texture from build-assets


@dataclass(frozen=True)
class Pool:
    """A raised pool: a stone rim round water that stands a little above the paving.
    ``width`` along x and ``length`` along z are the water's; the rim is outside them."""

    center: Plan
    width: float
    length: float
    water_level: float = 0.12  # m above the paving
    rim_width: float = 0.35
    rim_height: float = 0.2
    base: float = 0.0  # the paving it stands on, m (y)
    depth: float = 0.6  # of the water: its floor lies this far below the surface

    @property
    def footprint(self) -> Polygon:
        """The pool with its rim, in plan."""
        (x, z), w, ln, r = self.center, self.width / 2, self.length / 2, self.rim_width
        return Polygon([(x - w - r, z - ln - r), (x + w + r, z - ln - r),
                        (x + w + r, z + ln + r), (x - w - r, z + ln + r)])  # fmt: skip


@dataclass(frozen=True)
class GardenBed:
    """A planted bed in a garden, behind a low stone kerb (metres; ``width`` along x)."""

    center: Plan
    width: float
    length: float
    asset: str  # a planting texture from build-assets, covering the whole bed
    kerb_height: float = 0.15
    planting: str = ""  # a mesh of what grows in it (centred on the bed, x across, y along)

    @property
    def footprint(self) -> Polygon:
        (x, z), w, ln = self.center, self.width / 2, self.length / 2
        return Polygon([(x - w, z - ln), (x + w, z - ln), (x + w, z + ln), (x - w, z + ln)])


@dataclass(frozen=True)
class Tree:
    """A tree standing in a bed (metres): a trunk, then a crown that renderers' light traces
    treat as an upright ellipsoid (``crown_radius`` across, ``crown_half_height`` up and
    down from ``crown_y``, heights above ``base``); ``asset`` is its generated mesh."""

    kind: str  # "cypress", "orange"
    center: Plan
    trunk_radius: float
    trunk_height: float
    crown_y: float
    crown_radius: float
    crown_half_height: float
    asset: str
    base: float = 0.0  # the ground it stands on, m (y)
    density: float = 0.85  # the share of sunlight the crown stops (foliage lets some through)

    @property
    def top(self) -> float:
        return self.base + self.crown_y + self.crown_half_height


@dataclass(frozen=True)
class Solid:
    """A box of building mass (plan x and z, height y, metres): what the rooms look like from
    outside, for shadows cast across a court onto another room's windows."""

    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float


# How thick a court's walls are taken to be, outward from the court, for its shadows.
COURT_WALL_THICKNESS = 0.3


@dataclass(frozen=True)
class BirdStop:
    """A perch on a bird's round: where its feet are (x, y up, z), when it lands, when it
    leaves (seconds into its loop)."""

    at: Vec3
    arrive: float
    leave: float


@dataclass(frozen=True)
class Bird:
    """A bird and its looped round of perches. Renderers play it back from the clock alone:
    on a stop it sits (and pecks, if ``pecks``); from one stop's ``leave`` to the next's
    ``arrive`` (the last's next is the first, at ``period``) it flies a low arc between them,
    flapping at ``flap_hz``. ``body`` and ``wing`` are its mesh assets, their origin on the
    wings' hinge, ``stand`` above its feet; the wing is drawn twice, mirrored."""

    species: str
    body: str
    wing: str
    stops: tuple[BirdStop, ...]
    period: float
    stand: float
    flap_hz: float
    pecks: bool


@dataclass(frozen=True)
class SoundSource:
    """Where a sound comes from in a space (e.g. a fountain, a channel, a reciter)."""

    id: str
    position: Vec3
    kind: str  # what renderers should play there


@dataclass(frozen=True)
class Lamp:
    """A flame that lights its room after dark (what holds it is a ``PlacedMesh``)."""

    flame: Vec3
    room: str


@dataclass(frozen=True)
class View:
    id: str
    name: str
    eye: Vec3
    target: Vec3


@dataclass(frozen=True)
class Layout:
    id: str
    name: str
    rooms: tuple[Room, ...]
    objects: tuple[PlacedMesh, ...] = ()
    views: tuple[View, ...] = ()
    columns: tuple[Column, ...] = ()  # free-standing; rooms with bays add their own
    carpets: tuple[Carpet, ...] = ()
    pools: tuple[Pool, ...] = ()
    beds: tuple[GardenBed, ...] = ()
    trees: tuple[Tree, ...] = ()
    birds: tuple[Bird, ...] = ()
    sounds: tuple[SoundSource, ...] = ()
    lamps: tuple[Lamp, ...] = ()
    obstacles: tuple[tuple[Plan, ...], ...] = ()  # other plan polygons you can't walk through
    solids: tuple[Solid, ...] = ()  # building mass beyond the rooms' own (an iwan's pishtaq)
    # "map": as authored (x east, z north); "engine": carried into the renderers' right-handed
    # frame, z south, by core.frame.to_engine (pl-5xc), as every export is.
    frame: Literal["map", "engine"] = "map"

    def room(self, room_id: str) -> Room:
        return next(r for r in self.rooms if r.id == room_id)

    def footsteps(self, room_id: str) -> str:
        """What feet sound like on a room's floor (renderers find carpets by position): a
        roofed room holding a pool is a bath, its stone wet; otherwise its floor material."""
        room = self.room(room_id)
        bath = not room.open_to_sky and any(
            room.polygon.contains(Point(*p.center)) and p.base == room.level for p in self.pools
        )
        return "wet" if bath else room.materials.get("floor", "stone")

    def all_columns(self) -> list[Column]:
        """Free-standing columns plus one at every inner crossing of each room's bays."""
        out = list(self.columns)
        for room in self.rooms:
            if room.bays is not None:
                g = room.bays
                material = room.materials.get("columns", "stone")
                out += [
                    Column(p, COLUMN_RADIUS, g.spring, room.column_asset, material, room.level)
                    for p in g.columns()
                ]
        return out

    def walkable(self, margin: float = WALK_MARGIN, include_shut: bool = False) -> MultiPolygon:
        """Where a visitor's eye may be, as plan polygons (x, z): through open doors, and
        through shut ones too if ``include_shut`` (the area once they open)."""
        parts = []
        for room in self.rooms:
            parts.append(room.polygon.buffer(-margin, join_style="mitre"))
            for index, openings in room.openings.items():
                plane = room.wall_plane(index)
                for o in openings:
                    if o.kind == "door" and (include_shut or not o.shut):
                        parts.append(_passage(plane, o, margin))
                    elif o.kind == "niche":
                        parts.append(_niche_floor(plane, o, margin))
        area = unary_union(parts)
        blocked = (
            [c.footprint for c in self.all_columns()]
            + [Polygon(o) for o in self.obstacles]
            + [p.footprint for p in self.pools]
            + [b.footprint for b in self.beds]
        )
        for shape in blocked:
            area = area.difference(shape.buffer(margin))
        if isinstance(area, Polygon):
            area = MultiPolygon([area])
        return MultiPolygon([orient(p) for p in area.geoms if not p.is_empty])

    def massing(self) -> list[Solid]:
        """Every room as solid mass seen from outside, for the shadows buildings cast across a
        court: a roofed room is its footprint's box up to its height (a dome chamber is a
        stack of three: the square up to the drum, the drum, the dome); an open court is its
        walls, slabs standing outside it; and the layout's extra ``solids``."""
        out: list[Solid] = []
        for room in self.rooms:
            x0, z0, x1, z1 = room.polygon.bounds
            base = room.level
            if room.open_to_sky:
                t = COURT_WALL_THICKNESS
                top = base + room.height
                out += [
                    Solid(x0 - t, x0, base, top, z0 - t, z1 + t),
                    Solid(x1, x1 + t, base, top, z0 - t, z1 + t),
                    Solid(x0, x1, base, top, z0 - t, z0),
                    Solid(x0, x1, base, top, z1, z1 + t),
                ]
            elif room.dome is not None:
                d = room.dome
                cx, cz = d.center
                for half, y0, y1 in (
                    (d.half, 0.0, d.drum_foot),
                    (d.half * 0.886, d.drum_foot, d.drum_top),  # the drum's circle, as a square
                    (d.half * 0.6, d.drum_top, d.crown),  # the dome, a smaller square
                ):
                    out.append(
                        Solid(cx - half, cx + half, base + y0, base + y1, cz - half, cz + half)
                    )
            else:
                top = room.stair.rise + room.stair.headroom if room.stair else room.height
                out.append(Solid(x0, x1, base, base + top, z0, z1))
        return out + list(self.solids)

    def floor_at(self, x: float, z: float) -> float:
        """Height of the walking surface at plan point (x, z): its room's floor (or stair),
        0 outside every room."""
        p = Point(x, z)
        room = next((r for r in self.rooms if r.polygon.covers(p)), None)
        return 0.0 if room is None else room.floor_at(x, z)

    def _sunlit_doors(self, room: Room) -> set[str]:
        """Doors from a roofed ``room`` out to a room open to the sky: sunlight comes in
        through them. (An open room's own doors need nothing: its sky lights it.)"""
        if room.open_to_sky:
            return set()
        open_rooms = {r.id for r in self.rooms if r.open_to_sky}
        return {
            o.id
            for openings in room.openings.values()
            for o in openings
            if o.kind == "door" and o.to in open_rooms
        }

    def roofs(self) -> list[dict[str, Any]]:
        """The space glTF's nodes that roof a room: renderers take them off for the bird's-eye
        view (``cutaway``) and seal their edges from the sun."""
        out = [
            {"node": f"{r.id}/ceiling", "cutaway": True} for r in self.rooms if r.ceiling == "flat"
        ]
        placed: dict[str, int] = {}
        for o in self.objects:
            count = placed[o.asset] = placed.get(o.asset, 0) + 1
            for part in o.roof:
                node = placed_node(o.asset, count, part)
                out.append({"node": node, "cutaway": o.cutaway})
        return out

    def to_json(self) -> dict[str, Any]:
        return {
            "format": "persian-light-layout/1",
            "id": self.id,
            "name": self.name,
            "units": "m",
            "axes": (
                "y up, x east, z south (north = -z); plan points are [x, z]"
                if self.frame == "engine"
                else "a map: x east, z north; plan points are [x, z]"
            ),
            "rooms": [
                {**_room_json(r, self._sunlit_doors(r)), "footsteps": self.footsteps(r.id)}
                for r in self.rooms
            ],
            "objects": [
                {
                    "kind": "mesh",
                    "asset": o.asset,
                    "position": list(o.position),
                    "rotation_y": o.rotation_y,
                }
                for o in self.objects
            ],
            "roofs": self.roofs(),
            "columns": [
                {
                    "center": list(c.center),
                    "radius": c.radius,
                    "height": c.height,
                    "asset": c.asset,
                    "base": c.base,
                }
                for c in self.all_columns()
            ],
            "carpets": [
                {"center": list(c.center), "width": c.width, "length": c.length, "asset": c.asset}
                for c in self.carpets
            ],
            "pools": [
                {
                    "center": list(p.center),
                    "width": p.width,
                    "length": p.length,
                    "water_level": p.water_level,
                    "rim_width": p.rim_width,
                    "rim_height": p.rim_height,
                    "base": p.base,
                    "depth": p.depth,
                }
                for p in self.pools
            ],
            "beds": [
                {
                    "center": list(b.center),
                    "width": b.width,
                    "length": b.length,
                    "asset": b.asset,
                    "kerb_height": b.kerb_height,
                    "planting": b.planting,
                }
                for b in self.beds
            ],
            "trees": [
                {
                    "kind": t.kind,
                    "center": list(t.center),
                    "base": t.base,
                    "trunk_radius": t.trunk_radius,
                    "trunk_height": t.trunk_height,
                    "crown_y": t.crown_y,
                    "crown_radius": t.crown_radius,
                    "crown_half_height": t.crown_half_height,
                    "density": t.density,
                    "asset": t.asset,
                }
                for t in self.trees
            ],
            "birds": [
                {
                    "species": b.species,
                    "body": b.body,
                    "wing": b.wing,
                    "period": b.period,
                    "stand": b.stand,
                    "flap_hz": b.flap_hz,
                    "pecks": b.pecks,
                    "stops": [[*s.at, s.arrive, s.leave] for s in b.stops],
                }
                for b in self.birds
            ],
            "sounds": [
                {"id": s.id, "position": list(s.position), "kind": s.kind} for s in self.sounds
            ],
            "lamps": [{"flame": list(lamp.flame), "room": lamp.room} for lamp in self.lamps],
            "massing": [
                [round(v, 4) for v in (b.x0, b.x1, b.y0, b.y1, b.z0, b.z1)] for b in self.massing()
            ],
            "walkable": _walkable_json(self.walkable()),
            # Once every shut door is open (only when there are shut doors).
            **(
                {"walkable_open": _walkable_json(self.walkable(include_shut=True))}
                if any(o.shut for r in self.rooms for ops in r.openings.values() for o in ops)
                else {}
            ),
            "views": [
                {"id": v.id, "name": v.name, "eye": list(v.eye), "target": list(v.target)}
                for v in self.views
            ],
        }


def _walkable_json(area: MultiPolygon) -> list[dict[str, Any]]:
    return [
        {"outer": _ring(p.exterior.coords), "holes": [_ring(h.coords) for h in p.interiors]}
        for p in area.geoms
    ]


def _ring(coords: Any) -> list[list[float]]:
    pts = [[round(x, 4), round(z, 4)] for x, z in coords]
    return pts[:-1] if pts and pts[0] == pts[-1] else pts  # drop shapely's repeated end point


def _wall_strip_to_plan(plane: WallPlane, x0: float, x1: float, d0: float, d1: float) -> Polygon:
    """A plan rectangle spanning wall coordinates x0..x1, from d0 to d1 along the normal."""
    o, u, n = (np.asarray(a) for a in (plane.origin, plane.u, plane.normal))
    corners = [o + x * u + d * n for x, d in ((x0, d0), (x1, d0), (x1, d1), (x0, d1))]
    return Polygon([(c[0], c[2]) for c in corners])


def _passage(plane: WallPlane, door: Opening, margin: float) -> Polygon:
    x0, _, x1, _ = door.polygon.bounds
    # Narrower than the door by the margin on each side, reaching into both rooms.
    return _wall_strip_to_plan(plane, x0 + margin, x1 - margin, -2 * margin, 2 * margin)


def _niche_floor(plane: WallPlane, niche: Opening, margin: float) -> Polygon:
    x0, _, x1, _ = niche.polygon.bounds
    half = (x1 - x0) / 2
    # A half-disc behind the wall (the niche is semicircular in plan), shrunk by the margin.
    centre = plane.to_world((x0 + x1) / 2, 0.0)
    disc = Point(centre[0], centre[2]).buffer(max(half - margin, 0.0))
    behind = _wall_strip_to_plan(plane, x0, x1, -niche.depth, margin)
    return disc.intersection(behind)


def _room_json(room: Room, sunlit_doors: frozenset[str] | set[str] = frozenset()) -> dict[str, Any]:
    walls = []
    for i, _ in enumerate(room.walls()):
        plane = room.wall_plane(i)
        walls.append(
            {
                "id": f"{room.id}-wall-{i}",
                "length": room.wall_length(i),
                "outline": [list(p) for p in room.wall_outline(i)],
                "plane": _plane_json(plane),
                "openings": [
                    _opening_json(o, o.id in sunlit_doors) for o in room.openings.get(i, ())
                ],
                "textured": i not in room.plain_walls,
                "mesh": _wall_mesh(room, i),
            }
        )
    out: dict[str, Any] = {
        "id": room.id,
        "floor": [list(p) for p in room.floor],
        "height": room.height,
        "walls": walls,
        "polished_floor": room.polished_floor,
        "wall_texture": room.wall_texture,
        "ceiling": room.ceiling,
        "daylight": room.daylight,
        "haze": room.haze,
        "level": room.level,
    }
    if room.stair is not None:
        (fx, fz), (dx, dz), length = room.stair_frame()
        st = room.stair
        out["stair"] = {
            "foot": [fx, fz],
            "dir": [dx, dz],
            "length": length,
            "landing": st.landing,
            "rise": st.rise,
        }
    if room.skylight is not None:
        plane, (x0, x1, y0, y1) = room.skylight_plane()
        out["skylight"] = {
            "id": room.skylight.id,
            "glass": list(room.skylight.glass),
            "plane": _plane_json(plane),
            "panel": {"x0": x0, "x1": x1, "y0": y0, "y1": y1},
        }
    if room.dome is not None:
        out["dome"] = room.dome.to_json(room.dome_glass)
    if room.open_to_sky:
        plane, (x0, x1, y0, y1) = room.sky()
        out["sky"] = {
            "plane": _plane_json(plane),
            "panel": {"x0": x0, "x1": x1, "y0": y0, "y1": y1},
        }
    return out


def _plane_json(plane: WallPlane) -> dict[str, list[float]]:
    return {
        "origin": list(plane.origin),
        "u": list(plane.u),
        "v": list(plane.v),
        "normal": list(plane.normal),
    }


def _wall_mesh(room: Room, index: int) -> dict[str, Any]:
    """The wall with its openings cut out, triangulated, in wall coordinates.

    Renderers could cut and triangulate it themselves, but a doorway reaches the floor (its
    hole touches the wall's edge) and walls end in arches, and general-purpose triangulators
    left cracks in such shapes. So the core cuts it with shapely and triangulates it with
    constrained Delaunay triangulation, as the space glTF does; renderers just draw it.
    """
    shape = Polygon(room.wall_outline(index))
    holes = [o.polygon for o in room.openings.get(index, ())]
    if holes:
        shape = shape.difference(unary_union(holes))
    vertices: dict[tuple[float, float], int] = {}
    triangles = []
    for tri in shapely.constrained_delaunay_triangles(shape).geoms:
        ids = []
        for x, y in list(tri.exterior.coords)[:3]:
            key = (round(x, 5), round(y, 5))
            ids.append(vertices.setdefault(key, len(vertices)))
        if len(set(ids)) == 3:  # rounding can collapse a sliver to a line
            triangles.append(ids)
    return {"vertices": [list(v) for v in vertices], "triangles": triangles}


def _opening_json(o: Opening, sunlit: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": o.id,
        "kind": o.kind,
        "outlines": [[[round(x, 4), round(y, 4)] for x, y in ring] for ring in o.outlines],
    }
    if o.kind == "window":
        p = o.panel
        assert p is not None
        out["glass"] = list(o.glass)
        out["panel"] = {"x0": p.x0, "x1": p.x1, "y0": p.y0, "y1": p.y1}
    if o.kind == "door":
        out["to"] = o.to
        out["sunlit"] = sunlit  # opens to the sky: renderers let sunlight through
        if o.shut:
            out["shut"] = True  # closed for now: no way through, no light, until opened
    if o.kind == "niche":
        out["depth"] = o.depth
    return out


def _window_ring(window) -> tuple[tuple[float, float], ...]:
    return tuple((round(float(x), 6), round(float(y), 6)) for x, y in window.outline())


def window_opening(id: str, panel: GlassPanel, glass: tuple[str, ...]) -> Opening:
    # One hole per glazed arch. The glass texture covers the whole panel rectangle but is
    # transparent outside the arches, where the wall stays solid, and in open doorways.
    outlines = tuple(_window_ring(w) for i, w in enumerate(panel.windows) if i not in panel.doors)
    return Opening(id, "window", outlines, glass=glass, panel=panel)


def panel_doors(id: str, panel: GlassPanel, to: str) -> tuple[Opening, ...]:
    """The panel's open doorways, as doors into room ``to``."""
    return tuple(
        Opening(f"{id}-{i}", "door", (_window_ring(panel.windows[i]),), to=to) for i in panel.doors
    )


def mirrored(opening: Opening, kind: OpeningKind, id: str, to: str | None = None) -> Opening:
    """The same hole seen from the room on the other side of the wall: that wall's ``u``
    runs the other way, so x is mirrored."""
    outlines = tuple(tuple((-x, y) for x, y in ring[::-1]) for ring in opening.outlines)
    return Opening(id, kind, outlines, to=to)
