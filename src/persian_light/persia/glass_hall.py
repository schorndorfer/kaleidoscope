"""The Glass Hall, after the western (winter) shabestan of Nasir al-Mulk in Shiraz.

A long hall of 7 × 3 vaulted bays on two rows of six spiral columns. Its long east wall
holds seven orosi doors of stained glass, so the light performs in the morning; the
muqarnas niche is set into the west wall, facing the glass, where a mihrab would be.
Dimensions are estimates (about 28 × 13 m); the sources we found don't give them.
"""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from shapely import Polygon, constrained_delaunay_triangles
from shapely.geometry.polygon import orient

from persian_light.core.bays import BayGrid
from persian_light.core.layout import (
    Carpet,
    Layout,
    Opening,
    PlacedMesh,
    Room,
    SoundSource,
    Vec3,
    View,
    WallPlane,
    panel_doors,
    window_opening,
)
from persian_light.core.mesh import Mesh, rgba
from persian_light.persia import drafting, lamps, lantern
from persian_light.persia.muqarnas import MuqarnasSpec, build_mesh, opening_outline
from persian_light.persia.windows import GLASS_HALL_PANEL


def niche_opening(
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
# The niche's muqarnas hood: from the wall up, two tiers of triangles, a ring of squares,
# inverted jugs where the ring halves to 8 segments, triangles, and squares under the crown.
HALL_NICHE = MuqarnasSpec(
    ring_plan=((16, 0), (16, 0.5), (16, 0), (16, 0), (8, 0), (8, 0.5), (8, 0.5))
)
HALL_VAULTS_ASSET = "glass-hall-vaults"
HALL_WALL_ASSET = "hall-wall"  # brick, a tiled frieze, pink plaster (haft_rangi.py); not
# "glass-…": Godot's space.gd takes materials so named for window glass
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
    glass_ids: tuple[str, ...],
    carpet_ids: tuple[str, str, str] | None = None,
    door_to: str | None = None,
) -> Layout:
    """The Glass Hall, after the western (winter) shabestan of Nasir al-Mulk in Shiraz.

    A long hall of 7 × 3 vaulted bays on two rows of six columns. Its long east wall holds
    seven orosi doors of stained glass, so the light performs in the morning, sweeping
    across the floor as the sun climbs. The muqarnas niche is set into the west wall,
    facing the glass, where a mihrab would be.

    With ``door_to``, the middle orosi door stands open into that room (the courtyard);
    without, all seven are glazed.
    """
    panel = GLASS_HALL_PANEL if door_to else replace(GLASS_HALL_PANEL, doors=())
    doors = panel_doors("hall-east-door", panel, door_to) if door_to else ()
    floor = ((-6.5, -14.0), (6.5, -14.0), (6.5, 14.0), (-6.5, 14.0))
    east, west = 1, 3  # walls run south, east, north, west around the outline
    spec = HALL_NICHE
    niche_at: Vec3 = (-6.5, 0.0, 0.0)
    niche_turn = -90.0  # turns the niche's opening from -z to +x: east, into the hall
    plain = Room("hall", floor, HALL_BAYS.crown(), bays=HALL_BAYS)
    room = Room(
        plain.id,
        floor,
        plain.height,
        bays=HALL_BAYS,
        column_asset=HALL_COLUMN_ASSET,
        materials={"floor": "stone", "walls": "plaster", "ceiling": "plaster", "columns": "marble"},
        polished_floor=True,
        wall_texture=HALL_WALL_ASSET,
        openings={
            east: (window_opening("hall-east-glass", panel, glass_ids), *doors),
            west: (
                niche_opening(
                    "hall-west-niche", spec, plain.wall_plane(west), niche_at, niche_turn
                ),
            ),
        },
    )
    hung = lamps.aisle_lamps(HALL_BAYS, room.id)
    return Layout(
        id="glass-hall",
        name="The Glass Hall",
        rooms=(room,),
        carpets=hall_carpets(HALL_BAYS, carpet_ids) if carpet_ids else (),
        # A voice at the niche, where a reciter would stand facing the hall.
        sounds=(SoundSource("niche-voice", (niche_at[0] + 1.0, 1.5, niche_at[2]), "voice"),),
        objects=(
            PlacedMesh("muqarnas-niche", niche_at, niche_turn),
            PlacedMesh(HALL_VAULTS_ASSET, (0.0, 0.0, 0.0), roof=("vault", "arch", "soffit")),
            PlacedMesh(drafting.ASSET, drafting.POSITION),
            PlacedMesh(lantern.ASSET, lantern.flame()),
            *(PlacedMesh(lamps.ASSET, lamp.flame) for lamp in hung),
        ),
        lamps=hung,
        obstacles=(drafting.footprint(), lantern.footprint(), *east_piers()),
        views=(
            View("glass", "Glass", (-4.0, 1.6, -6.0), (6.5, 2.4, -1.0)),
            View("muqarnas", "Muqarnas", (-3.4, 1.6, 0.8), (-6.6, 3.6, 0.0)),
            View("looking-up", "Look up", (-7.0, 1.6, 0.2), (-7.6, 5.6, 0.0)),
            View("vaults", "Vaults", (0.0, 1.6, 9.0), (0.0, 7.0, 2.0)),
        ),
    )


# Estimated from the winter hall photographs. Keep the glass plane and the
# courtyard threshold fixed, and bring the room-side face towards the viewer.
REVEAL_DEPTH = 0.45
BAY_SPAN = HALL_BAYS.zs[1] - HALL_BAYS.zs[0]
FACE_HEIGHT = math.ceil(HALL_BAYS.crown())


def east_piers():
    """Solid footprints between the openings, leaving the central passage clear."""
    x = HALL_BAYS.xs[-1]
    ends = [GLASS_HALL_PANEL.x0]
    for w in GLASS_HALL_PANEL.windows:
        ends.extend((w.center_x - w.width / 2, w.center_x + w.width / 2))
    ends.append(GLASS_HALL_PANEL.x1)
    for a, b in zip(ends[::2], ends[1::2], strict=True):
        yield ((x - REVEAL_DEPTH, a), (x, a), (x, b), (x - REVEAL_DEPTH, b))


def hall_masonry() -> Mesh:
    """The wall face and seven arched returns share the glass outline down to the floor."""
    x = HALL_BAYS.xs[-1]
    front = x - REVEAL_DEPTH
    vertices = []
    uv = []
    faces = []
    parts = []
    for w, start, end in zip(
        GLASS_HALL_PANEL.windows, HALL_BAYS.zs[:-1], HALL_BAYS.zs[1:], strict=True
    ):
        ring = w.outline().round(6)
        ring[[0, -1], 1] = 0  # carry the jambs down past the woodwork, no raised threshold
        # Meet the vault along the bay, extending slightly into the shell.
        top = [(z, HALL_BAYS.height(front, z) + 0.02) for z in np.linspace(end, start, 25)]
        face = Polygon([(start, 0), *ring, (end, 0), *top])
        for triangle in constrained_delaunay_triangles(face).geoms:
            base = len(vertices)
            for z, h in orient(triangle).exterior.coords[:-1]:
                vertices.append((front, -z, h))
                uv.append(((z - start) / BAY_SPAN, h / FACE_HEIGHT))
            parts.append("spandrel")
            faces.append((base, base + 1, base + 2))
        # Unroll the brick courses around the arch at their real length.
        distance = 0.0
        for a, b in zip(ring[:-1], ring[1:], strict=True):
            base = len(vertices)
            length = float(np.linalg.norm(b - a))
            for p, d in ((a, distance), (b, distance + length)):
                for depth in (0, REVEAL_DEPTH):
                    vertices.append((front + depth, -p[0], p[1]))
                    uv.append((depth / 2.32, (d + 0.5) / 12))
            faces.extend(((base, base + 1, base + 3), (base, base + 3, base + 2)))
            parts.extend(("masonry", "masonry"))
            distance += length
    return Mesh(
        np.array(vertices),
        np.array(faces),
        np.tile(rgba("#bf8963"), (len(vertices), 1)).astype(np.uint8),
        parts,
        np.array(uv),
    )
