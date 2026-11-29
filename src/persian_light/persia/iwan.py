"""An iwan built round a muqarnas hood: tympanum, barrel vault, pishtaq and masonry shell.

An *iwan* is a vaulted hall open at one end, its opening framed by a tall rectangular
façade, the *pishtaq*, that rises above the roofline. Here the iwan's back is the
generated muqarnas hood (``persia.muqarnas``): the hood's stepped opening sits under the
iwan's pointed arch, and a flat *tympanum* closes the gap between them. A pointed barrel
vault on straight jambs runs forward from the hood to the pishtaq; the arch is cut through
the pishtaq's thickness (its *reveal*), and a plain masonry block closes the whole from
behind and above, so the iwan can stand in a space and be seen from outside.

The arch has the hood's span. It must clear every step of the hood's opening, so its
springing height is found from the opening outline itself (``arch_spring``).

Coordinates are the hood's plan coordinates: metres, z up, the hood opening toward +y
with its front edge on y = 0. The iwan runs forward to its façade at y = ``depth``; the
pishtaq stands proud of that, to ``depth + pishtaq_thickness``. The mesh is placed the way
the hood is (same origin and turn), and its faces look into the iwan or outward.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import Polygon, box

from persian_light.core.bays import arch_rise
from persian_light.core.mesh import Mesh, rgba
from persian_light.persia.muqarnas import MuqarnasSpec, build_mesh, opening_outline
from persian_light.persia.tiles import TileDesign

COLORS = {
    "tympanum": "#e4c9be",  # rose-and-ivory tile
    "vault": "#e4c9be",
    "jamb": "#e9dcc6",  # lime plaster
    "reveal": "#2f5d9e",  # cobalt tile
    "pishtaq": "#c98a7e",  # rose tile
    "shell": "#c7ae8c",  # buff brick
}


@dataclass(frozen=True)
class IwanSpec:
    hood: MuqarnasSpec
    depth: float = 3.0  # the barrel, from the hood's opening to the façade
    frame: float = 1.2  # the pishtaq either side of the arch
    above: float = 1.8  # how far the pishtaq rises above the arch's apex
    pishtaq_thickness: float = 0.5
    shell: float = 0.6  # masonry round the vault and the hood
    clearance: float = 0.15  # the arch above the hood's highest step

    @property
    def half(self) -> float:
        return self.hood.radius

    @property
    def span(self) -> float:
        return 2 * self.hood.radius


def arch_spring(spec: IwanSpec) -> float:
    """The arch's springing height: low enough to look right, high enough that the arch
    clears every point of the hood's opening by ``clearance``."""
    outline = opening_outline(build_mesh(spec.hood))
    need = max(z - arch_rise(spec.span, x) for x, z in outline)
    return max(need + spec.clearance, spec.hood.spring)


@dataclass(frozen=True)
class IwanDims:
    spring: float  # where the arch springs
    apex: float
    top: float  # the pishtaq's top
    roof: float  # the shell's flat roof


def dims(spec: IwanSpec) -> IwanDims:
    s = float(arch_spring(spec))
    apex = s + arch_rise(spec.span, 0.0)
    return IwanDims(s, apex, apex + spec.above, apex + spec.shell)


def arch_outline(spec: IwanSpec, n: int = 48) -> tuple[tuple[float, float], ...]:
    """The iwan's arch as a ring in the hood's plan x and height z, from the left foot over
    the apex to the right foot: the opening through the pishtaq, and a doorway's outline."""
    d = dims(spec)
    xs = np.linspace(-spec.half, spec.half, n + 1)
    top = [(float(x), d.spring + arch_rise(spec.span, float(x))) for x in xs]
    return ((-spec.half, 0.0), *top, (spec.half, 0.0))


def iwan_tiles(spec: IwanSpec) -> dict[str, TileDesign]:
    """Tile designs for the textured parts; the reveal's repeat spans its thickness."""
    return {
        "pishtaq": TileDesign("4.8.8", 62, "qajar-arch", period=0.6),
        "tympanum": TileDesign("4.8.8", 62, "qajar-rose", period=0.6),
        "vault": TileDesign("4.8.8", 62, "qajar-rose", period=1.2),
        "reveal": TileDesign(
            "4.8.8", 62, "qajar-cobalt", period=spec.pishtaq_thickness, tile_size=0.25
        ),
    }


Facing = Callable[[np.ndarray], np.ndarray]


class _Builder:
    def __init__(self, tiles: dict[str, TileDesign]) -> None:
        self.verts: list[np.ndarray] = []
        self.uvs: list[np.ndarray] = []
        self.faces: list[list[int]] = []
        self.colors: list[str] = []
        self.parts: list[str] = []
        self.tiles = tiles

    def add(self, pts: np.ndarray, tris, part: str, facing: Facing, uv=None) -> None:
        """Triangles over ``pts`` (n, 3), wound so each faces along ``facing(centroid)``.
        ``uv`` is in metres; it's divided by the part's tile period."""
        base = len(self.verts)
        self.verts.extend(pts)
        period = self.tiles[part].period if part in self.tiles else 1.0
        self.uvs.extend(np.zeros((len(pts), 2)) if uv is None else np.asarray(uv) / period)
        self.colors.extend([COLORS[part]] * len(pts))
        for tri in tris:
            a, b, c = (pts[i] for i in tri)
            if np.dot(np.cross(b - a, c - a), facing((a + b + c) / 3)) < 0:
                tri = (tri[0], tri[2], tri[1])
            self.faces.append([base + i for i in tri])
            self.parts.append(part)

    def grid(self, pts: np.ndarray, part: str, facing: Facing, uv=None) -> None:
        rows, cols, _ = pts.shape
        tris = []
        for i in range(rows - 1):
            for j in range(cols - 1):
                k = i * cols + j
                tris += [(k, k + 1, k + cols + 1), (k, k + cols + 1, k + cols)]
        self.add(pts.reshape(-1, 3), tris, part, facing, None if uv is None else uv.reshape(-1, 2))

    def flat(self, shape, to3d: Callable[[float, float], tuple], part: str, facing: Facing) -> None:
        """A planar polygon (with holes, cut by shapely) in its own 2D coordinates, placed
        by ``to3d``; UVs are the 2D coordinates."""
        for tri in shapely.constrained_delaunay_triangles(shape).geoms:
            ring = list(tri.exterior.coords)[:3]
            self.add(np.array([to3d(u, v) for u, v in ring]), [(0, 1, 2)], part, facing, ring)

    def build(self) -> Mesh:
        return Mesh(
            np.array(self.verts, dtype=float),
            np.array(self.faces, dtype=np.int64),
            np.array([rgba(c) for c in self.colors], dtype=np.uint8),
            self.parts,
            np.array(self.uvs, dtype=float),
        )


def _const(v) -> Facing:
    d = np.asarray(v, dtype=float)
    return lambda _: d


def build_iwan(spec: IwanSpec, n: int = 48) -> Mesh:
    """Everything round the hood, as one mesh (the hood itself is its own asset)."""
    d = dims(spec)
    R, D, t, F, S = spec.half, spec.depth, spec.pishtaq_thickness, spec.frame, spec.shell
    b = _Builder(iwan_tiles(spec))
    xs = np.linspace(-R, R, n + 1)

    def arch(x: float) -> float:
        return d.spring + arch_rise(spec.span, x)

    arch_poly = Polygon(arch_outline(spec, n))
    # Arc length along the arch from the apex, for UVs that follow the curve.
    arch_pts = np.array([(x, arch(x)) for x in xs])
    seg = np.linalg.norm(np.diff(arch_pts, axis=0), axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg)])
    arc -= arc[n // 2]  # 0 at the apex

    # Tympanum: under the arch, over the hood's stepped opening, at y = 0, facing into
    # the iwan.
    hood_opening = Polygon(opening_outline(build_mesh(spec.hood)))
    b.flat(
        arch_poly.difference(hood_opening), lambda x, z: (x, 0.0, z), "tympanum", _const((0, 1, 0))
    )

    # Jambs: straight walls up to the springing, either side of the barrel.
    for side in (-1, 1):
        quad = np.array(
            [[side * R, 0, 0], [side * R, D, 0], [side * R, D, d.spring], [side * R, 0, d.spring]]
        )
        b.add(quad, [(0, 1, 2), (0, 2, 3)], "jamb", _const((-side, 0, 0)))

    # Barrel vault: the arch carried from the tympanum to the façade, seen from below.
    ys = np.linspace(0.0, D, 7)
    pts = np.array([[[x, y, arch(x)] for x in xs] for y in ys])
    uv = np.stack(np.broadcast_arrays(arc[None, :], ys[:, None]), axis=-1)
    b.grid(pts, "vault", lambda c: np.array([-c[0], 0.0, d.spring - c[2]]) + [0, 0, -0.01], uv)

    # Pishtaq: its front face, the arch cut out of it.
    front = box(-R - F, 0.0, R + F, d.top).difference(arch_poly)
    b.flat(front, lambda x, z: (x, D + t, z), "pishtaq", _const((0, 1, 0)))

    # Reveal: the arch through the pishtaq's thickness, tiled continuously down the jambs.
    yr = np.array([D, D + t])
    across = yr - (D + t / 2)  # −t/2…t/2: one repeat across the reveal
    pts = np.array([[[x, y, arch(x)] for x in xs] for y in yr])
    uv = np.stack(np.broadcast_arrays(across[:, None], arc[None, :]), axis=-1)
    b.grid(pts, "reveal", lambda c: np.array([-c[0], 0.0, d.spring - c[2]]) + [0, 0, -0.01], uv)
    for side in (-1, 1):
        x = side * R
        end = arc[-1] if side > 0 else arc[0]  # continue the arc length past the springing
        sign = 1 if side > 0 else -1
        quad = np.array([[x, D, 0], [x, D + t, 0], [x, D + t, d.spring], [x, D, d.spring]])
        quv = np.array(
            [
                [across[0], end + sign * d.spring],
                [across[1], end + sign * d.spring],
                [across[1], end],
                [across[0], end],
            ]
        )
        b.add(quad, [(0, 1, 2), (0, 2, 3)], "reveal", _const((-side, 0, 0)), quv)

    # The pishtaq's sides and top, and the masonry block behind it.
    for side in (-1, 1):
        x = side * (R + F)
        quad = np.array([[x, D, 0], [x, D + t, 0], [x, D + t, d.top], [x, D, d.top]])
        b.add(quad, [(0, 1, 2), (0, 2, 3)], "shell", _const((side, 0, 0)))
    top = np.array(
        [[-R - F, D, d.top], [R + F, D, d.top], [R + F, D + t, d.top], [-R - F, D + t, d.top]]
    )
    b.add(top, [(0, 1, 2), (0, 2, 3)], "shell", _const((0, 0, 1)))
    back = -(R + S)
    W = R + S
    for side in (-1, 1):
        quad = np.array(
            [[side * W, back, 0], [side * W, D, 0], [side * W, D, d.roof], [side * W, back, d.roof]]
        )
        b.add(quad, [(0, 1, 2), (0, 2, 3)], "shell", _const((side, 0, 0)))
    quad = np.array([[-W, back, 0], [W, back, 0], [W, back, d.roof], [-W, back, d.roof]])
    b.add(quad, [(0, 1, 2), (0, 2, 3)], "shell", _const((0, -1, 0)))
    roof = np.array([[-W, back, d.roof], [W, back, d.roof], [W, D, d.roof], [-W, D, d.roof]])
    b.add(roof, [(0, 1, 2), (0, 2, 3)], "shell", _const((0, 0, 1)))
    # The pishtaq's back, wherever the block doesn't cover it: above the roof (the pishtaq
    # rises above the roofline) and, if it's wider than the block, at its sides.
    exposed = box(-R - F, 0.0, R + F, d.top).difference(box(-W, 0.0, W, d.roof))
    if not exposed.is_empty:
        b.flat(exposed, lambda x, z: (x, D, z), "shell", _const((0, -1, 0)))
    # Where the block is wider than the pishtaq, its front face closes the gap at y = D.
    if S > F:
        for side in (-1, 1):
            x0, x1 = sorted((side * (R + F), side * W))
            quad = np.array([[x0, D, 0], [x1, D, 0], [x1, D, d.roof], [x0, D, d.roof]])
            b.add(quad, [(0, 1, 2), (0, 2, 3)], "shell", _const((0, 1, 0)))
    return b.build()
