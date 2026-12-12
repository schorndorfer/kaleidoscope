"""The drafting table's lamp (pl-0z9.10): a hanging fānūs over the table's corner in the Glass
Hall, eight coloured panes between brass posts, a pierced cap above and an open base below,
a candle inside. Its glass is the last design drawn at the table (the renderers draw it); here
are its form and place, the glass it starts with (the table's opening design), and the rule
both renderers' light follows: which glass the ray from the flame to a point crosses.

Our composition: we found no source for a lantern over a drafting table in this hall
(docs/expert-review.md). docs/superpowers/specs/2026-12-12-drafting-lamp-design.md.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from persian_light.core.frame import engine_vector
from persian_light.core.layout import Plan, Vec3
from persian_light.core.mesh import Mesh, rgba
from persian_light.core.shapes import limb
from persian_light.core.tilings import TILINGS, archimedean
from persian_light.persia import drafting
from persian_light.persia.glass import GlassDesign
from persian_light.persia.lamps import _lathe
from persian_light.persia.palettes import PALETTES
from persian_light.persia.pattern import DEFAULT_ANGLE, edge_for_radius

ASSET = "drafting-lantern"
GLASS_ASSET = "drafting-lantern-glass"
SIDES = 8
RADIUS = 0.19  # the panes' corners from the axis, m
GLASS = 0.5  # the panes' height, m
BASE = 1.4  # the base ring's foot above the floor, m
RING = 0.05  # the base ring's height, below the glass
CAP = 0.3  # the pierced cap above the glass
CANDLE = 0.17  # the flame above the glass's foot
INSET = 0.2  # the axis in from each of the table's two edges
POST = 0.008  # the corner posts' radius
STRIP_PX_PER_M = 800  # the glass strip: 4x the windows' 200, so thrown lead lines stay crisp
WINDOW_PX_PER_M = 100  # GlassDesign's star_radius_px is at this many px per metre
COLORS = {
    "brass": "#6b4a1f",
    GLASS_ASSET: "#f6ead0",
    "wax": "#efe6d2",
    "flame": "#ffb050",
}

_STEP = 2 * math.pi / SIDES
_APOTHEM = RADIUS * math.cos(math.pi / SIDES)
_PANE = 2 * RADIUS * math.sin(math.pi / SIDES)


def position() -> Vec3:
    """The lantern's axis at the base ring's foot, map frame: over the table's corner toward
    the east glass (+x) and the hall's south end wall (−z)."""
    x, _, z = drafting.POSITION
    return (x + drafting.WIDTH / 2 - INSET, BASE, z - drafting.DEPTH / 2 + INSET)


def pane_bottom() -> float:
    return BASE + RING


def flame() -> Vec3:
    x, _, z = position()
    return (x, pane_bottom() + CANDLE, z)


def glass_at(point: Vec3, at: Vec3 | None = None) -> tuple[str, float, float] | None:
    """Where the ray from the flame (or ``at``) to ``point`` (map frame) leaves the lantern:
    through a pane, ``("glass", u, v)``, u once round from the +x corner post, anticlockwise
    seen from above, v up the glass; through the pierced cap, ``("cap", u, v)``, u the same
    way round, v by elevation from the glass's top edge (0) to straight up (1); or through the
    open base, ``("base", 0, 0)``. None at the flame itself."""
    fx, fy, fz = flame() if at is None else at
    dx, dy, dz = point[0] - fx, point[1] - fy, point[2] - fz
    across = math.hypot(dx, dz)
    if across < 1e-6:  # within a micrometre of the axis (a renderer's 32-bit point): up or down
        if abs(dy) < 1e-12:
            return None
        return ("cap", 0.0, 1.0) if dy > 0 else ("base", 0.0, 0.0)
    theta = math.atan2(dz, dx) % (2 * math.pi)
    k = min(int(theta // _STEP), SIDES - 1)
    normal = (k + 0.5) * _STEP
    t = _APOTHEM / (dx * math.cos(normal) + dz * math.sin(normal))
    y = fy + t * dy
    top = pane_bottom() + GLASS
    if y < pane_bottom():
        return ("base", 0.0, 0.0)
    if y > top:
        lowest = math.atan2(top - fy, _APOTHEM)
        v = (math.atan2(dy, across) - lowest) / (math.pi / 2 - lowest)
        return ("cap", theta / (2 * math.pi), min(max(v, 0.0), 1.0))
    post = (RADIUS * math.cos(k * _STEP), RADIUS * math.sin(k * _STEP))
    s = math.hypot(t * dx - post[0], t * dz - post[1])
    return ("glass", (k + min(s / _PANE, 1.0)) / SIDES, (y - pane_bottom()) / GLASS)


def strip_px() -> tuple[int, int]:
    """The glass strip's size in pixels: once round the lantern by the glass's height."""
    return round(SIDES * _PANE * STRIP_PX_PER_M), round(GLASS * STRIP_PX_PER_M)


def window_radius_px(scale: float = 1.0) -> float:
    """The windows' star size (``GlassDesign``'s default, at the drawn scale) on the strip."""
    return GlassDesign("", 0, "").star_radius_px * STRIP_PX_PER_M / WINDOW_PX_PER_M * scale


def strip_radius(tiling: str, scale: float = 1.0) -> float:
    """The star radius to draw the strip at: the windows', nudged so a whole number of the
    tiling's repeats goes once round, where its lattice has a vector along x. Other designs
    (Penrose, girih, the Darb-i Imam) keep the windows' size and close with one seam."""
    radius = window_radius_px(scale)
    if tiling not in TILINGS:
        return radius
    a = archimedean(tiling).a
    if abs(a[1]) > 1e-9:
        return radius
    width, _ = strip_px()
    period = math.hypot(*a) * edge_for_radius(tiling, radius)
    repeats = max(1, round(width / period))
    return radius * width / (repeats * period)


# The table's opening design (drafting.ts and drafting.gd open on 4.8.8), as the lantern's
# first glass.
OPENING_TILING = "4.8.8"
OPENING = GlassDesign(
    OPENING_TILING,
    DEFAULT_ANGLE.get(OPENING_TILING, 62.0),
    next(iter(PALETTES)),
    star_radius_px=strip_radius(OPENING_TILING),
)


def footprint(margin: float = 0.05) -> tuple[Plan, ...]:
    """The lantern's disc on the floor plan, a little larger: walkers keep from under it."""
    x, _, z = position()
    r = RADIUS + 0.025 + margin  # to the base ring's rim
    return tuple(
        (x + r / math.cos(math.pi / 16) * math.cos(a), z + r / math.cos(math.pi / 16) * math.sin(a))
        for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)
    )


def lantern_mesh(chain: float) -> Mesh:
    """The lantern with its flame at the origin (plan coordinates, z up), its chain reaching
    ``chain`` metres above. The panes carry ``glass_at``'s (u, v) as UVs, bottom-left origin as
    the mesh's other UVs: the glTF writer turns them to (u, 1 − v), top-left, which is where the
    renderers' tints sample the glass, so the panes and their light agree."""
    lo, hi = -CANDLE, GLASS - CANDLE  # the glass's foot and top, from the flame
    pieces: list[tuple[str, np.ndarray, np.ndarray, np.ndarray | None]] = []
    for k in range(SIDES):
        a0, a1 = k * _STEP, (k + 1) * _STEP
        p0 = (RADIUS * math.cos(a0), RADIUS * math.sin(a0))
        p1 = (RADIUS * math.cos(a1), RADIUS * math.sin(a1))
        v = np.array([[*p0, lo], [*p1, lo], [*p1, hi], [*p0, hi]])
        uv = np.array(
            [[k / SIDES, 0.0], [(k + 1) / SIDES, 0.0], [(k + 1) / SIDES, 1.0], [k / SIDES, 1.0]]
        )
        pieces.append((GLASS_ASSET, v, np.array([(0, 1, 2), (0, 2, 3)]), uv))
        pieces.append(
            ("brass", *limb(np.array([*p0, lo - RING]), np.array([*p0, hi]), POST, POST), None)
        )
    ring = (
        (RADIUS + 0.025, lo - RING),
        (RADIUS + 0.025, lo),
        (RADIUS - 0.01, lo),
        (RADIUS - 0.01, lo - RING),
    )
    pieces.append(("brass", *_lathe(ring, SIDES), None))
    top = (
        (RADIUS + 0.025, hi),
        (RADIUS + 0.01, hi + 0.025),
        (RADIUS * 0.75, hi + 0.09),
        (RADIUS * 0.35, hi + 0.21),
        (0.03, hi + CAP),
        (0.0, hi + CAP),
    )
    pieces.append(("brass", *_lathe(top, 2 * SIDES), None))
    finial = (
        (0.0, hi + CAP),
        (0.025, hi + CAP + 0.02),
        (0.012, hi + CAP + 0.05),
        (0.0, hi + CAP + 0.09),
    )
    pieces.append(("brass", *_lathe(finial, 16), None))
    pieces.append(
        (
            "brass",
            *limb(np.array([0, 0, hi + CAP + 0.09]), np.array([0, 0, chain]), 0.006, 0.006),
            None,
        )
    )
    pieces.append(
        ("wax", *_lathe(((0.0, -0.12), (0.014, -0.12), (0.014, -0.02), (0.0, -0.02)), 16), None)
    )
    pieces.append(("flame", *_lathe(((0.0, -0.02), (0.008, -0.008), (0.0, 0.02)), 12), None))

    verts, faces, colors, parts, uvs = [], [], [], [], []
    n = 0
    for part, v, f, uv in pieces:
        verts.append(v)
        faces.append(np.asarray(f) + n)
        colors += [rgba(COLORS[part])] * len(v)
        parts += [part] * len(f)
        uvs.append(uv if uv is not None else np.zeros((len(v), 2)))
        n += len(v)
    return Mesh(
        np.concatenate(verts),
        np.concatenate(faces).astype(np.int64),
        np.array(colors, dtype=np.uint8),
        parts,
        np.concatenate(uvs),
    )


def port_params() -> dict[str, Any]:
    """What the renderers' ports are told, in their frame (x east, y up, z south)."""
    x, _, z = drafting.POSITION
    hx, hz = drafting.WIDTH / 2, drafting.DEPTH / 2
    a = engine_vector((x - hx, drafting.HEIGHT, z - hz))
    b = engine_vector((x + hx, drafting.HEIGHT, z + hz))
    return {
        "flame": list(engine_vector(flame())),
        "radius": RADIUS,
        "glass": GLASS,
        "sides": SIDES,
        "pane_bottom": pane_bottom(),
        "cap": CAP,
        "strip": list(strip_px()),
        "px_per_m": STRIP_PX_PER_M,
        "window_radius_px": window_radius_px(),
        "table_top": [
            min(a[0], b[0]),
            drafting.HEIGHT,
            min(a[2], b[2]),
            max(a[0], b[0]),
            max(a[2], b[2]),
        ],
    }
