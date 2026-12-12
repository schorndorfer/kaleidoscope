"""Persian vaults: the mesh for a grid of vaulted bays, as in Nasir al-Mulk's winter hall.

There, columns stand at the grid's inner intersections, pointed arches spring from them
along every bay edge, and each bay is closed by a shallow vault. No dome. The geometry
(arch profiles, vault surface) is shared in ``core.bays``; this module meshes it in the
Persian manner, tiled as at Nasir al-Mulk: rose star patterns on the vaults, ivory on rose
on the arch faces, ivory on cobalt under the arches (``persia.tiles``).

Texture coordinates are distances along the surface divided by the part's tile period:
on each vault, arc length along the mesh's grid lines measured from the crown, which keeps
the tiles close to square up the steep sides and puts a star at every crown; on the arch
faces, horizontal distance from the apex and height; under the arches, across the strip
(one repeat spans it) and arc length along it.

A vault can have an *oculus* at its crown, as a hammam's do: a star-shaped hole whose glass
lies flat across it. Such vaults are meshed in rings round the hole rather than on a square
grid, so the hole's edge is exact, and that edge is held level at the crown, where the glass
is.
"""

from __future__ import annotations

import math

import numpy as np
from shapely.geometry import LineString, Polygon

from persian_light.core.bays import VAULT_SEGMENTS, BayGrid, arch_rise
from persian_light.core.mesh import Mesh, rgba
from persian_light.persia.tiles import TileDesign

# Vertex colours: the average look of each part, for renderers that ignore textures.
COLORS = {
    "vault": "#e4c9be",  # rose-and-ivory painted tile
    "arch": "#c98a7e",  # rose tile, as in the Pink Mosque
    "soffit": "#b49a78",  # cream brick, blue-patterned, under each arch
}


def vault_tiles(grid: BayGrid) -> dict[str, TileDesign]:
    """The tile design for each textured part. Under the arches one repeat spans the
    strip, so its period is the arch's width."""
    return {
        # A painted field of flowers, a great rosette at each crown (pl-51j.2).
        "vault": TileDesign("4.8.8", 62, "qajar-rose", period=1.2, motif="floral"),
        "arch": TileDesign("4.8.8", 62, "qajar-arch", period=0.6),
        # Patterned brick under the arches, blue-glazed bricks picking out diamonds.
        "soffit": TileDesign(
            "4.8.8", 62, "qajar-cobalt", period=grid.rib_width, tile_size=0, motif="brick"
        ),
    }


def matte_parts(grid: BayGrid) -> tuple[str, ...]:
    """The textured parts that aren't glazed tile: the brick under the arches."""
    return tuple(p for p, d in vault_tiles(grid).items() if d.motif == "brick")


def arc_lengths(points: np.ndarray, axis: int, centre: int) -> np.ndarray:
    """Distance along a grid of points, following ``axis``, signed from index ``centre``."""
    steps = np.linalg.norm(np.diff(points, axis=axis), axis=-1)
    shape = list(steps.shape)
    shape[axis] = 1
    s = np.concatenate([np.zeros(shape), np.cumsum(steps, axis=axis)], axis=axis)
    return s - np.take(s, [centre], axis=axis)


def oculus_radii(oculus: tuple[tuple[float, float], ...], spokes: int) -> np.ndarray:
    """How far the edge of ``oculus`` (a polygon round the origin, star-shaped from it) is
    from its centre at each of ``spokes`` evenly spaced angles from +x toward +z."""
    edge = Polygon(oculus).exterior
    far = 2 * max(math.hypot(x, z) for x, z in oculus)
    out = []
    for t in np.linspace(0, 2 * math.pi, spokes, endpoint=False):
        hit = LineString([(0, 0), (far * math.cos(t), far * math.sin(t))]).intersection(edge)
        out.append(min(math.hypot(*c) for g in getattr(hit, "geoms", [hit]) for c in g.coords))
    return np.array(out)


def build_vaults(
    grid: BayGrid,
    n: int = VAULT_SEGMENTS,
    oculus: tuple[tuple[float, float], ...] | None = None,
    colors: dict[str, str] | None = None,
    spokes: int = 128,
) -> Mesh:
    """Vaults over every bay plus the arches between bays, as one mesh with texture
    coordinates for ``vault_tiles(grid)``. ``n`` must be even, so a grid line runs through
    each crown and apex.

    With ``oculus`` (a plan polygon round the origin), every vault has that hole at its
    crown, meshed with ``spokes`` vertices round it; make it a multiple of the star's
    points (times 4, for the bay's corners) so its corners are vertices. ``colors``
    replaces the parts' vertex colours (``COLORS``).

    Vertices are in plan coordinates (x, −z, height) so the glTF exporter's plan-to-y-up
    rotation puts them back at world (x, height, z).
    """
    if n % 2:
        raise ValueError("n must be even")
    palette = {**COLORS, **(colors or {})}
    tiles = vault_tiles(grid)
    verts: list[list[float]] = []
    uvs: list[np.ndarray] = []
    faces: list[list[int]] = []
    colors: list[str] = []
    parts: list[str] = []

    def add_quad_grid(points: np.ndarray, uv: np.ndarray, part: str, down: bool) -> None:
        """points: (rows, cols, 3) world (x, y, z); uv: (rows, cols, 2) in metres, divided
        here by the part's tile period. Faces point down if ``down``, else sideways toward
        +normal of the grid's winding (callers order rows/cols accordingly)."""
        rows, cols, _ = points.shape
        base = len(verts)
        uvs.append(uv.reshape(-1, 2) / tiles[part].period)
        for p in points.reshape(-1, 3):
            verts.append([p[0], -p[2], p[1]])
            colors.append(palette[part])
        for i in range(rows - 1):
            for j in range(cols - 1):
                a = base + i * cols + j
                b, c, d = a + 1, a + cols + 1, a + cols
                for tri in ((a, b, c), (a, c, d)):
                    if down:
                        p0, p1, p2 = (np.array(verts[k]) for k in tri)
                        if np.cross(p1 - p0, p2 - p0)[2] > 0:  # plan z up: flip to face down
                            tri = (tri[0], tri[2], tri[1])
                    faces.append(list(tri))
                    parts.append(part)

    # Vaults.
    radii = oculus_radii(oculus, spokes) if oculus is not None else None
    for x0, x1, z0, z1 in grid.bays():
        if radii is not None:
            pts = _ringed_vault(grid, (x0, x1, z0, z1), radii, n // 2)
            uv = np.stack([pts[..., 0] - pts[0, 0, 0], pts[..., 2] - pts[0, 0, 2]], axis=-1)
            add_quad_grid(pts, uv, "vault", down=True)
            continue
        xs = np.linspace(x0, x1, n + 1)
        zs = np.linspace(z0, z1, n + 1)
        pts = np.array([[[x, grid.height(x, z), z] for x in xs] for z in zs])
        uv = np.stack([arc_lengths(pts, 1, n // 2), arc_lengths(pts, 0, n // 2)], axis=-1)
        add_quad_grid(pts, uv, "vault", down=True)

    # Arches along interior grid lines: a soffit strip under the crease between two vaults,
    # and a face on each side running up to the vault surface.
    half = grid.rib_width / 2
    for axis, lines, spans in (("x", grid.xs[1:-1], grid.zs), ("z", grid.zs[1:-1], grid.xs)):
        for line in lines:
            for s0, s1 in zip(spans[:-1], spans[1:], strict=True):
                ts = np.linspace(s0, s1, n + 1)
                mid, span = (s0 + s1) / 2, s1 - s0

                def world(
                    t: float, across: float, y: float, axis: str = axis, line: float = line
                ) -> list[float]:
                    # axis "x": the arch lies in the plane x = line and runs along z.
                    return [line + across, y, t] if axis == "x" else [t, y, line + across]

                soffit = [
                    grid.spring + max(arch_rise(span, t - mid) - grid.rib_depth, 0.0) for t in ts
                ]
                strip = np.array(
                    [
                        [world(t, -half, y), world(t, half, y)]
                        for t, y in zip(ts, soffit, strict=True)
                    ]
                )
                along = arc_lengths(strip, 0, n // 2)[:, 0]
                # Across the strip: one repeat (−½…½), so a star runs along the middle.
                across = np.array([-half, half])
                uv = np.stack(np.broadcast_arrays(across[None, :], along[:, None]), axis=-1)
                add_quad_grid(strip, uv, "soffit", down=True)
                for side in (-half, half):
                    top = []
                    for t in ts:
                        px, _, pz = world(t, side, 0.0)
                        top.append(grid.height(px, pz))
                    face = np.array(
                        [
                            [world(t, side, y0), world(t, side, y1)]
                            for t, y0, y1 in zip(ts, soffit, top, strict=True)
                        ]
                    )
                    uv = np.stack(np.broadcast_arrays((ts - mid)[:, None], face[:, :, 1]), axis=-1)
                    add_quad_grid(face, uv, "arch", down=False)

    return Mesh(
        np.array(verts, dtype=float),
        np.array(faces, dtype=np.int64),
        np.array([rgba(c) for c in colors], dtype=np.uint8),
        parts,
        np.concatenate(uvs),
    )


def _ringed_vault(
    grid: BayGrid, bay: tuple[float, float, float, float], radii: np.ndarray, rings: int
) -> np.ndarray:
    """A vault meshed in rings from the oculus's edge (radii by angle round the crown) out
    to the bay's edges: (rings + 1, spokes + 1, 3) world points, the last spoke repeating
    the first. The innermost ring lies level at the crown, where the glass is."""
    x0, x1, z0, z1 = bay
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    hx, hz = (x1 - x0) / 2, (z1 - z0) / 2
    crown = grid.height(cx, cz)
    angles = np.linspace(0, 2 * math.pi, len(radii), endpoint=False)
    out = np.empty((rings + 1, len(radii) + 1, 3))
    for k, (t, r0) in enumerate(zip(angles, radii, strict=True)):
        c, s = math.cos(t), math.sin(t)
        r1 = min(
            hx / abs(c) if abs(c) > 1e-12 else math.inf, hz / abs(s) if abs(s) > 1e-12 else math.inf
        )
        for i in range(rings + 1):
            r = r0 + (r1 - r0) * i / rings
            x, z = cx + r * c, cz + r * s
            y = crown if i == 0 else grid.height(x, z)
            if i == rings:  # exactly on the bay's edge, where the arches are
                x, z = min(max(x, x0), x1), min(max(z, z0), z1)
            out[i, k] = (x, y, z)
    out[:, -1] = out[:, 0]
    return out
