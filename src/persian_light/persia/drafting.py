"""The drafting table (pl-aul.1): a table in the Glass Hall where you draw star patterns as the
glass's were drawn, choosing the tiling, the contact angle and the palette.

The core owns the table (its size, where it stands, its mesh) and the pattern's data: the
tilings as lattices of regular polygons (core/tilings.py), the palettes, each tiling's
usual angle. The web viewer draws the pattern live from that, with its own port of Hankin's
construction (web/src/drafting.ts), and checks the port against ``reference_stars``: the
core's stars for each tiling's polygons at a few angles.

Girih is drawn there too (pl-aul.2), from a patch the core grows (persia/girih.py): its
hidden tiles, their straps and the regions the straps enclose, ready to colour. Its straps
leave every edge at girih's own 54°, so its angle doesn't turn.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from shapely.geometry import box

from persian_light.core.geometry import regular_polygon
from persian_light.core.layout import Layout, Plan, Vec3
from persian_light.core.mesh import Mesh, rgba
from persian_light.core.tilings import TILINGS, archimedean
from persian_light.persia import girih_subdivision, penrose
from persian_light.persia.girih import STRAP_ANGLE, grow_patch, straps, tile_regions
from persian_light.persia.hankin import hankin, hankin_segments
from persian_light.persia.palettes import GIRIH_SLOTS, LEAD, PALETTES, jitter_factor
from persian_light.persia.pattern import DEFAULT_ANGLE, ROSETTE_MIN_SIDES

ASSET = "drafting-table"
DATA_ASSET = "drafting-data"

# A plain table, wide enough for a sheet and a straightedge, at writing height.
WIDTH = 1.4  # along x
DEPTH = 0.9  # along z
HEIGHT = 0.82  # to the top of the board
BOARD = 0.04  # the board's thickness
LEG = 0.06  # square legs
COLORS = {"board": "#8a6440", "legs": "#5a3b22"}

# In the Glass Hall's north-east bay, under the east glass, so a summer morning's coloured
# light falls on it; you stand at its south side, facing north.
POSITION: Vec3 = (4.333, 0.0, -12.3)

REFERENCE_ANGLES = (35.0, 50.0, 62.0, 75.0)
# The girih patch, in edges round the centre: enough to cover the table's sheet at the
# viewer's scale (a decagon 14 cm across: about ±15 edges by ±10).
GIRIH_HALF = (17.0, 11.0)
DECAGON_CIRCUMRADIUS = 1 / (2 * np.sin(np.pi / 10))  # for unit edges


def _pts(a) -> list[list[float]]:
    return np.round(
        np.asarray(a, dtype=float), 3
    ).tolist()  # a thousandth of an edge: under a pixel


def girih_json() -> dict[str, Any]:
    """A girih patch at unit edge, grown from a decagon at the origin (as the glass's):
    its tiles, each tile's straps (from an edge's midpoint to where it meets its partner),
    and the regions they enclose, each with its colour slot in a palette (GIRIH_SLOTS) and
    the hand-made glass's brightness jitter (ground pieces, merging across tiles, have none)."""
    hx, hz = GIRIH_HALF
    tiles = grow_patch(box(-hx, -hz, hx, hz), center=(0.0, 0.0))
    regions = []
    for i, t in enumerate(tiles):
        j = jitter_factor(t.vertices.mean(axis=0) * 50)
        for r in tile_regions(t, STRAP_ANGLE):
            regions.append(
                {
                    "tile": i,
                    "slot": GIRIH_SLOTS["ground" if r.ground else r.tile_kind],
                    "jitter": 1.0 if r.ground else round(j, 4),
                    "polygon": _pts(np.asarray(r.polygon.exterior.coords)[:-1]),
                }
            )
    return {
        "strap_angle": STRAP_ANGLE,
        "radius": DECAGON_CIRCUMRADIUS,
        "tiles": [
            {
                "kind": t.kind,
                "vertices": _pts(t.vertices),
                "straps": [_pts([a, b]) for a, b in straps(t.vertices, STRAP_ANGLE)],
            }
            for t in tiles
        ],
        "regions": regions,
    }


def footprint(position: Vec3 = POSITION, margin: float = 0.05) -> tuple[Plan, ...]:
    """The table on the floor plan, a little larger: walkers keep off it."""
    x, _, z = position
    hx, hz = WIDTH / 2 + margin, DEPTH / 2 + margin
    return ((x - hx, z - hz), (x + hx, z - hz), (x + hx, z + hz), (x - hx, z + hz))


def table_mesh() -> Mesh:
    """The table in plan coordinates (x, y, up), its origin on the floor under the board's
    centre: the board (top and edges) and four legs. The board's top is plain wood; the
    viewer lays the drawing on it."""
    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    colors: list[str] = []
    parts: list[str] = []

    def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, part: str) -> None:
        # Sides and top, each quad counter-clockwise seen from outside.
        quads = [
            [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],  # -y
            [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],  # +x
            [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],  # +y
            [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],  # -x
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],  # top
            [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)],  # bottom
        ]
        for q in quads:
            base = len(verts)
            verts.extend(q)
            faces.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
            colors.extend([COLORS[part]] * 4)
            parts.extend([part, part])

    hx, hy = WIDTH / 2, DEPTH / 2
    box(-hx, hx, -hy, hy, HEIGHT - BOARD, HEIGHT, "board")
    inset = 0.08
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (hx - inset), sy * (hy - inset)
            box(cx - LEG / 2, cx + LEG / 2, cy - LEG / 2, cy + LEG / 2, 0.0, HEIGHT - BOARD, "legs")
    return Mesh(
        np.array(verts, dtype=float),
        np.array(faces, dtype=np.int64),
        np.array([rgba(c) for c in colors], dtype=np.uint8),
        parts,
    )


def tiling_json(name: str) -> dict[str, Any]:
    """A tiling at unit edge: its lattice and the regular polygons in one cell."""
    spec = archimedean(name)
    return {
        "a": list(spec.a),
        "b": list(spec.b),
        "shapes": [
            {
                "sides": s.sides,
                "circumradius": s.circumradius,
                "start_angle": s.start_angle,
                "offset": list(s.offset),
            }
            for s in spec.shapes
        ],
        "default_angle": DEFAULT_ANGLE[name],
    }


def reference_stars() -> list[dict[str, Any]]:
    """The core's Hankin stars for every polygon of each tiling's cell, at a few angles, for
    the viewer's port to check itself against."""
    out = []
    for name in TILINGS:
        spec = archimedean(name)
        for angle in REFERENCE_ANGLES:
            for k, s in enumerate(spec.shapes):
                verts = regular_polygon(s.offset, s.sides, s.circumradius, s.start_angle)
                star = hankin(verts, angle)
                out.append(
                    {
                        "tiling": name,
                        "shape": k,
                        "angle": angle,
                        "midpoints": star.midpoints.round(9).tolist(),
                        "inner": star.inner.round(9).tolist(),
                    }
                )
    return out


PENROSE_ANGLE = 36.0  # the thin rhombs' star points meet at their centres: tenfold rosettes
# Not 36° itself: there two star points just touch at the thin rhomb's centre, and whether
# the pieces either side are one or two turns on rounding (they're one colour either way).
PENROSE_REFERENCE_ANGLES = (30.0, 40.0, 45.0, 60.0)


def penrose_json() -> dict[str, Any]:
    """Penrose rhombs (pl-rgs) for the table: the viewer makes its own patch at any size
    and angle, so this is its usual angle, its colour slots, and what to check its port
    against: a small patch's rhombs, and some rhombs' straps (``hankin_segments``, in order)
    and pieces (their areas, smallest first, and whether each is ground) at a few angles."""
    half = (4.0, 3.0)
    small = penrose.patch(*half)
    picks = [t for t in small if t.kind == penrose.THICK][:2] + [
        t for t in small if t.kind == penrose.THIN
    ][:2]
    straps = []
    for t in picks:
        for angle in PENROSE_REFERENCE_ANGLES:
            pieces = sorted(
                (r.polygon.area, 1 if r.ground else 0) for r in penrose.regions(t, angle)
            )
            straps.append(
                {
                    "vertices": t.vertices.tolist(),
                    "angle": angle,
                    "segments": [
                        [a.tolist(), b.tolist()] for a, b in hankin_segments(t.vertices, angle)
                    ],
                    "regions": [[round(a, 9), g] for a, g in pieces],
                }
            )
    return {
        "default_angle": PENROSE_ANGLE,
        "slots": penrose.SLOTS,
        "reference": {
            "half": list(half),
            "rhombs": [{"kind": t.kind, "vertices": _pts(t.vertices)} for t in small],
            "straps": straps,
        },
    }


# The Darb-i Imam's two scales on the sheet: small edges round the centre (the viewer draws a
# small edge a fifth of its "radius", 14 px on the sheet's 1320 × 820).
DARB_HALF = (48.0, 30.0)


def darb_json() -> dict[str, Any]:
    """Girih within girih (pl-1gd) for the table: each small kind's straps and pieces once, in
    the frame of its template (unit edge), and where each small tile lies (its template's
    first vertex and the angle of its first edge); with the large tiles and their straps, in
    small edges. Compact where girih's exports every piece."""
    big, small = girih_subdivision.darb_i_imam(
        (-DARB_HALF[0], -DARB_HALF[1], DARB_HALF[0], DARB_HALF[1])
    )
    kinds = sorted({t.kind for t in small})
    templates = {}
    for kind in kinds:
        t = girih_subdivision.tile_template(kind)
        tile = girih_subdivision.GirihTile(kind, t)
        templates[kind] = {
            "vertices": _pts(t),
            "straps": [_pts([a, b]) for a, b in straps(t, STRAP_ANGLE)],
            "regions": [
                {"ground": r.ground, "polygon": _pts(np.asarray(r.polygon.exterior.coords)[:-1])}
                for r in tile_regions(tile, STRAP_ANGLE)
            ],
        }
    placed = []
    for t in small:
        m, a = girih_subdivision._frame(t)
        placed.append(
            [
                kinds.index(t.kind),
                round(float(a[0]), 4),
                round(float(a[1]), 4),
                round(math.atan2(m[1, 0], m[0, 0]), 6),
            ]
        )
    return {
        "ratio": girih_subdivision.RATIO,
        "kinds": kinds,
        "templates": templates,
        "small": placed,
        "large": [
            {
                "kind": t.kind,
                "vertices": _pts(t.vertices),
                "straps": [_pts([a, b]) for a, b in straps(t.vertices, STRAP_ANGLE)],
            }
            for t in big
        ],
    }


def to_json() -> dict[str, Any]:
    return {
        "table": {"width": WIDTH, "depth": DEPTH, "height": HEIGHT},
        "tilings": {name: tiling_json(name) for name in TILINGS},
        "palettes": {name: list(colors) for name, colors in PALETTES.items()},
        "lead": LEAD,
        "rosette_min_sides": ROSETTE_MIN_SIDES,
        "reference": reference_stars(),
        "girih": girih_json(),
        "girih_slots": GIRIH_SLOTS,
        "penrose": penrose_json(),
        "darb": darb_json(),
    }


EAST_GLASS = "hall-east-glass"  # the opening the table sets


def picture_x(x: float) -> float:
    """The east glass picture's column, in the panel's metres, for the plan's wall position
    `x`: mirrored, as the renderers show it (`window_strips`)."""
    from persian_light.persia.windows import GLASS_HALL_PANEL as panel

    return panel.x0 + panel.x1 - x


def window_strips(layout: Layout) -> list[dict[str, float]]:
    """Which strip of the hall's east glass picture (``hall-window``) is which window, for
    setting one at a time (pl-0z9.2): ``u0`` to ``u1`` across the picture, from 0 to 1, each
    from halfway to the window before to halfway to the next; north to south. The arches stand
    side by side, so a strip holds one whole, its frame too, and the mask gives its shape. The
    middle arch is the open door to the court: no glass, no strip.

    The picture reads as authored from inside the hall: the renderers carry each wall into
    their frame running the other way (core/frame.py) and lay the picture along it. So the
    window at x along the plan's wall shows through the picture's column at `picture_x(x)`,
    mirrored from where the plan's own axis would put it."""
    from persian_light.persia.windows import GLASS_HALL_PANEL as panel  # (it imports this)

    xs = sorted(w.center_x for i, w in enumerate(panel.windows) if i not in panel.doors)
    cuts = [panel.x0, *((a + b) / 2 for a, b in zip(xs, xs[1:], strict=False)), panel.x1]
    span = panel.x1 - panel.x0
    hall = layout.room("hall")
    (east,) = (w for w, os in hall.openings.items() if any(o.id == EAST_GLASS for o in os))
    plane = hall.wall_plane(east)
    strips = [
        {"u0": (picture_x(b) - panel.x0) / span, "u1": (picture_x(a) - panel.x0) / span, "x": x}
        for a, b, x in zip(cuts[:-1], cuts[1:], xs, strict=True)
    ]
    strips.sort(key=lambda s: -plane.to_world(s.pop("x"), 0.0)[2])
    return strips
