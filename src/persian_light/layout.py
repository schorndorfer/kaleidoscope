"""Room layouts: where the walls, openings, objects and walkable floor of a space are.

A layout is the plan of a space in world coordinates (metres, y up, north = +z). The
renderers read it as JSON and build the space from it; the architecture lives here.

Plan points are (x, z). Each room's floor outline is stored counter-clockwise when
plotted with x to the right and z up; walking along it, the room is on the left. Each
edge is a wall, and each wall gets a ``WallPlane`` whose origin is the wall's midpoint at
floor level, with ``u`` along the wall and ``v`` up, so its normal ``u × v`` points into
the room. Openings (windows, doors, niches) are polygons in those wall coordinates.

The walkable area is computed: each room's floor shrunk by a margin, plus a passage
through every door and the floor of every niche, minus columns and other obstacles.

Columns are also *occluders*: the renderers trace sunlight from each surface toward the
glass, and a column in the way casts a shadow in the coloured light.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from persian_light.muqarnas import MuqarnasSpec, build_mesh, opening_outline
from persian_light.vaults import BayGrid, arch_rise
from persian_light.windows import GLASS_HALL_PANEL, GlassPanel

Vec3 = tuple[float, float, float]
Plan = tuple[float, float]
OpeningKind = Literal["window", "door", "niche"]

# How close you may walk to a wall, in metres.
WALK_MARGIN = 0.4
COLUMN_RADIUS = 0.3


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

    @property
    def polygon(self) -> Polygon | MultiPolygon:
        return unary_union([Polygon(o) for o in self.outlines])


@dataclass(frozen=True)
class Room:
    id: str
    floor: tuple[Plan, ...]  # counter-clockwise outline (see module docstring)
    height: float  # flat-topped walls; with bays, the walls rise in arches to the vaults
    openings: dict[int, tuple[Opening, ...]] = field(default_factory=dict)  # by wall index
    bays: BayGrid | None = None  # vaulted bays; columns stand at the inner grid crossings
    column_asset: str | None = None  # mesh for those columns

    def __post_init__(self) -> None:
        if not Polygon(self.floor).exterior.is_ccw:
            raise ValueError(f"room {self.id!r}: floor outline must be counter-clockwise")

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
        return WallPlane(origin=((ax + bx) / 2, 0.0, (az + bz) / 2), u=u, v=(0.0, 1.0, 0.0))

    def wall_length(self, index: int) -> float:
        (ax, az), (bx, bz) = self.walls()[index]
        return math.hypot(bx - ax, bz - az)

    def wall_outline(self, index: int, samples: int = 16) -> tuple[tuple[float, float], ...]:
        """The wall's shape in its own coordinates, counter-clockwise from bottom left.

        Without bays it's a rectangle up to ``height``. With bays, the top follows the
        pointed arch of each bay along the wall, up to where the vaults meet it.
        """
        half = self.wall_length(index) / 2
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
                top.append((float(x), self.bays.spring + arch_rise(span, float(x) - mid)))
        return ((-half, 0.0), (half, 0.0), *[(round(x, 6), round(y, 6)) for x, y in top[::-1]])


@dataclass(frozen=True)
class PlacedMesh:
    """A generated mesh asset placed in the world. ``rotation_y`` is in degrees."""

    asset: str
    position: Vec3
    rotation_y: float = 0.0


@dataclass(frozen=True)
class Column:
    """A round column standing on the floor, as a vertical cylinder (metres)."""

    center: Plan
    radius: float  # the widest point: renderers block light with a cylinder this size
    height: float
    asset: str | None = None  # a generated column mesh to draw; a plain cylinder if None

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
    obstacles: tuple[tuple[Plan, ...], ...] = ()  # other plan polygons you can't walk through

    def room(self, room_id: str) -> Room:
        return next(r for r in self.rooms if r.id == room_id)

    def all_columns(self) -> list[Column]:
        """Free-standing columns plus one at every inner crossing of each room's bays."""
        out = list(self.columns)
        for room in self.rooms:
            if room.bays is not None:
                g = room.bays
                out += [Column(p, COLUMN_RADIUS, g.spring, room.column_asset) for p in g.columns()]
        return out

    def walkable(self, margin: float = WALK_MARGIN) -> MultiPolygon:
        """Where a visitor's eye may be, as plan polygons (x, z)."""
        parts = []
        for room in self.rooms:
            parts.append(room.polygon.buffer(-margin, join_style="mitre"))
            for index, openings in room.openings.items():
                plane = room.wall_plane(index)
                for o in openings:
                    if o.kind == "door":
                        parts.append(_passage(plane, o, margin))
                    elif o.kind == "niche":
                        parts.append(_niche_floor(plane, o, margin))
        area = unary_union(parts)
        blocked = [c.footprint for c in self.all_columns()] + [Polygon(o) for o in self.obstacles]
        for shape in blocked:
            area = area.difference(shape.buffer(margin))
        if isinstance(area, Polygon):
            area = MultiPolygon([area])
        return MultiPolygon([orient(p) for p in area.geoms if not p.is_empty])

    def to_json(self) -> dict[str, Any]:
        return {
            "format": "persian-light-layout/1",
            "id": self.id,
            "name": self.name,
            "units": "m",
            "axes": "y up, north = +z; plan points are [x, z]",
            "rooms": [_room_json(r) for r in self.rooms],
            "objects": [
                {
                    "kind": "mesh",
                    "asset": o.asset,
                    "position": list(o.position),
                    "rotation_y": o.rotation_y,
                }
                for o in self.objects
            ],
            "columns": [
                {"center": list(c.center), "radius": c.radius, "height": c.height, "asset": c.asset}
                for c in self.all_columns()
            ],
            "carpets": [
                {"center": list(c.center), "width": c.width, "length": c.length, "asset": c.asset}
                for c in self.carpets
            ],
            "walkable": [
                {"outer": _ring(p.exterior.coords), "holes": [_ring(h.coords) for h in p.interiors]}
                for p in self.walkable().geoms
            ],
            "views": [
                {"id": v.id, "name": v.name, "eye": list(v.eye), "target": list(v.target)}
                for v in self.views
            ],
        }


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


def _room_json(room: Room) -> dict[str, Any]:
    walls = []
    for i, _ in enumerate(room.walls()):
        plane = room.wall_plane(i)
        walls.append(
            {
                "id": f"{room.id}-wall-{i}",
                "length": room.wall_length(i),
                "outline": [list(p) for p in room.wall_outline(i)],
                "plane": {
                    "origin": list(plane.origin),
                    "u": list(plane.u),
                    "v": list(plane.v),
                    "normal": list(plane.normal),
                },
                "openings": [_opening_json(o) for o in room.openings.get(i, ())],
            }
        )
    return {
        "id": room.id,
        "floor": [list(p) for p in room.floor],
        "height": room.height,
        "walls": walls,
    }


def _opening_json(o: Opening) -> dict[str, Any]:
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
    if o.kind == "niche":
        out["depth"] = o.depth
    return out


def _window_opening(id: str, panel: GlassPanel, glass: tuple[str, ...]) -> Opening:
    # One hole per arch. The glass texture covers the whole panel rectangle but is
    # transparent outside the arches, where the wall stays solid.
    outlines = tuple(
        tuple((round(float(x), 6), round(float(y), 6)) for x, y in w.outline())
        for w in panel.windows
    )
    return Opening(id, "window", outlines, glass=glass, panel=panel)


def _niche_opening(
    id: str, spec: MuqarnasSpec, plane: WallPlane, centre: Vec3, rotation_y: float = 0.0
) -> Opening:
    # Unrotated, the muqarnas mesh opens toward world -z with its plan x along world x (see
    # export/gltf.py). Turned by rotation_y about the vertical (as three.js does), plan x
    # points along (cos θ, 0, -sin θ). Map its opening outline into this wall's coordinates.
    t = math.radians(rotation_y)
    along = np.array([math.cos(t), 0.0, -math.sin(t)])
    pts = []
    for x, h in opening_outline(build_mesh(spec)):
        p = np.asarray(centre) + x * along + np.array([0.0, h, 0.0])
        wx, wy = plane.to_wall((float(p[0]), float(p[1]), float(p[2])))
        pts.append((round(wx, 6), round(wy, 6)))
    return Opening(id, "niche", (tuple(pts),), depth=spec.radius)


# The Glass Hall's bays: 7 along the hall (north-south) by 3 across, after the winter hall of
# Nasir al-Mulk, whose two rows of six columns divide it the same way. Dimensions are
# estimates (about 28 × 13 m); the sources we found don't give them.
HALL_BAYS = BayGrid(
    xs=(-6.5, -6.5 + 13 / 3, 6.5 - 13 / 3, 6.5),
    zs=tuple(-14.0 + 4.0 * i for i in range(8)),
    spring=4.2,
)
HALL_VAULTS_ASSET = "glass-hall-vaults"
HALL_COLUMN_ASSET = "glass-hall-column"
CARPET_CLEARANCE = 0.45  # keeps carpets clear of the column bases at the bay corners


def hall_carpet_size(grid: BayGrid) -> tuple[float, float]:
    """One carpet size for every bay of a regular grid, leaving stone around the columns."""
    return (
        round(grid.xs[1] - grid.xs[0] - 2 * CARPET_CLEARANCE, 2),
        round(grid.zs[1] - grid.zs[0] - 2 * CARPET_CLEARANCE, 2),
    )


def hall_carpets(grid: BayGrid, assets: tuple[str, str, str]) -> tuple[Carpet, ...]:
    """A carpet in every bay: the first design down the central aisle, the other two
    alternating along the side aisles, as carpets are laid in a prayer hall."""
    width, length = hall_carpet_size(grid)
    centre, side_a, side_b = assets
    out = []
    for i, (x0, x1) in enumerate(zip(grid.xs[:-1], grid.xs[1:], strict=True)):
        for j, (z0, z1) in enumerate(zip(grid.zs[:-1], grid.zs[1:], strict=True)):
            middle = i == (len(grid.xs) - 2) // 2
            asset = centre if middle else (side_a if (i + j) % 2 == 0 else side_b)
            out.append(Carpet(((x0 + x1) / 2, (z0 + z1) / 2), width, length, asset))
    return tuple(out)


def glass_hall(
    glass_ids: tuple[str, ...], carpet_ids: tuple[str, str, str] | None = None
) -> Layout:
    """The Glass Hall, after the western (winter) shabestan of Nasir al-Mulk in Shiraz.

    A long hall of 7 × 3 vaulted bays on two rows of six columns. Its long east wall holds
    seven orosi doors of stained glass, so the light performs in the morning, sweeping
    across the floor as the sun climbs. The muqarnas niche is set into the west wall,
    facing the glass, where a mihrab would be.
    """
    floor = ((-6.5, -14.0), (6.5, -14.0), (6.5, 14.0), (-6.5, 14.0))
    east, west = 1, 3  # walls run south, east, north, west around the outline
    spec = MuqarnasSpec()
    niche_at: Vec3 = (-6.5, 0.0, 0.0)
    niche_turn = -90.0  # turns the niche's opening from -z to +x: east, into the hall
    plain = Room("hall", floor, HALL_BAYS.crown(), bays=HALL_BAYS)
    room = Room(
        plain.id,
        floor,
        plain.height,
        bays=HALL_BAYS,
        column_asset=HALL_COLUMN_ASSET,
        openings={
            east: (_window_opening("hall-east-glass", GLASS_HALL_PANEL, glass_ids),),
            west: (
                _niche_opening(
                    "hall-west-niche", spec, plain.wall_plane(west), niche_at, niche_turn
                ),
            ),
        },
    )
    return Layout(
        id="glass-hall",
        name="The Glass Hall",
        rooms=(room,),
        carpets=hall_carpets(HALL_BAYS, carpet_ids) if carpet_ids else (),
        objects=(
            PlacedMesh("muqarnas-niche", niche_at, niche_turn),
            PlacedMesh(HALL_VAULTS_ASSET, (0.0, 0.0, 0.0)),
        ),
        views=(
            View("glass", "Glass", (-4.0, 1.6, -6.0), (6.5, 2.4, -1.0)),
            View("muqarnas", "Muqarnas", (-3.4, 1.6, 0.8), (-6.6, 3.6, 0.0)),
            View("looking-up", "Look up", (-7.0, 1.6, 0.2), (-7.6, 5.6, 0.0)),
            View("vaults", "Vaults", (0.0, 1.6, 9.0), (0.0, 7.0, 2.0)),
        ),
    )
