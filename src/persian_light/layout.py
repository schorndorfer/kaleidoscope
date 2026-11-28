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
from persian_light.windows import GLASS_HALL_PANEL, GlassPanel

Vec3 = tuple[float, float, float]
Plan = tuple[float, float]
OpeningKind = Literal["window", "door", "niche"]

# How close you may walk to a wall, in metres.
WALK_MARGIN = 0.4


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
    height: float
    openings: dict[int, tuple[Opening, ...]] = field(default_factory=dict)  # by wall index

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
    radius: float
    height: float

    @property
    def footprint(self) -> Polygon:
        return Point(self.center).buffer(self.radius, quad_segs=16)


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
    columns: tuple[Column, ...] = ()
    obstacles: tuple[tuple[Plan, ...], ...] = ()  # other plan polygons you can't walk through

    def room(self, room_id: str) -> Room:
        return next(r for r in self.rooms if r.id == room_id)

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
        blocked = [c.footprint for c in self.columns] + [Polygon(o) for o in self.obstacles]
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
                {"center": list(c.center), "radius": c.radius, "height": c.height}
                for c in self.columns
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


def _niche_opening(id: str, spec: MuqarnasSpec, plane: WallPlane, centre: Vec3) -> Opening:
    # The muqarnas mesh opens toward world -z with plan x along world x (see export/gltf.py);
    # map its opening outline into this wall's coordinates.
    pts = []
    for x, h in opening_outline(build_mesh(spec)):
        wx, wy = plane.to_wall((centre[0] + x, centre[1] + h, centre[2]))
        pts.append((round(wx, 6), round(wy, 6)))
    return Opening(id, "niche", (tuple(pts),), depth=spec.radius)


def glass_hall(glass_ids: tuple[str, ...]) -> Layout:
    """The Glass Hall: the prototype's 20 × 12 m hall, 7 m high, with three arched windows in
    the south wall, a row of four columns in front of them, and the muqarnas niche set into
    the north wall, facing the glass."""
    room = Room("hall", floor=((-10, -6), (10, -6), (10, 6), (-10, 6)), height=7.0)
    south, north = 0, 2
    spec = MuqarnasSpec()
    niche_at: Vec3 = (0.0, 0.0, 6.0)
    room = Room(
        room.id,
        room.floor,
        room.height,
        openings={
            south: (_window_opening("hall-south-glass", GLASS_HALL_PANEL, glass_ids),),
            north: (_niche_opening("hall-north-niche", spec, room.wall_plane(north), niche_at),),
        },
    )
    return Layout(
        id="glass-hall",
        name="The Glass Hall",
        rooms=(room,),
        objects=(PlacedMesh("muqarnas-niche", niche_at),),
        # A row of columns parallel to the glass, as in the Nasir al-Mulk winter hall: they
        # stand in the coloured light and cast long shadows across it.
        columns=tuple(Column((x, -2.5), 0.3, room.height) for x in (-7.5, -2.5, 2.5, 7.5)),
        views=(
            View("glass", "Glass", (1.5, 1.6, 4.0), (0.0, 2.6, -6.0)),
            View("muqarnas", "Muqarnas", (1.4, 1.6, 1.4), (0.0, 3.6, 6.6)),
            View("looking-up", "Look up", (0.2, 1.6, 5.4), (0.0, 5.6, 7.1)),
        ),
    )
