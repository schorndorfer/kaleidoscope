"""Small shapes and vertex colours that generators build plants, creatures and fittings from,
and how a mesh says it sways in the wind."""

from __future__ import annotations

import numpy as np

from persian_light.core.mesh import Mesh


def unit(v: np.ndarray) -> np.ndarray:
    """``v`` (a vector, or rows of them) at length 1."""
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def rgba_rows(rgb: np.ndarray) -> np.ndarray:
    """Rows of red, green and blue (0…255, clipped) as opaque RGBA vertex colours."""
    rgb = np.clip(rgb, 0, 255)
    return np.concatenate([rgb, np.full((len(rgb), 1), 255.0)], axis=1).astype(np.uint8)


def limb(
    a: np.ndarray, b: np.ndarray, r0: float, r1: float, seg: int = 6
) -> tuple[np.ndarray, np.ndarray]:
    """A tapered branch from a to b, open at both ends."""
    axis = unit(b - a)
    side = unit(np.cross(axis, [0.0, 0.0, 1.0] if abs(axis[2]) < 0.9 else [1.0, 0.0, 0.0]))
    up = np.cross(axis, side)
    ang = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    ring = np.cos(ang)[:, None] * side + np.sin(ang)[:, None] * up
    v = np.concatenate([a + r0 * ring, b + r1 * ring])
    i = np.arange(seg)
    j = (i + 1) % seg
    return v, np.concatenate([np.stack([i, j, j + seg], 1), np.stack([i, j + seg, i + seg], 1)])


def ball() -> tuple[np.ndarray, np.ndarray]:
    """A unit sphere, coarse (an octahedron split once: 32 faces)."""
    v = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]
    f = [[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]]
    verts = [np.array(p, float) for p in v]
    out = []
    mid: dict[tuple[int, int], int] = {}

    def m(a: int, b: int) -> int:
        key = (min(a, b), max(a, b))
        if key not in mid:
            verts.append(unit(verts[a] + verts[b]))
            mid[key] = len(verts) - 1
        return mid[key]

    for a, b, c in f:
        ab, bc, ca = m(a, b), m(b, c), m(c, a)
        out += [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]
    return np.array(verts), np.array(out)


def with_sway(mesh: Mesh, weights: dict[str, np.ndarray | float]) -> Mesh:
    """``mesh`` with each vertex's sway in the wind (0 still … 1 most) in its colour's alpha,
    as 1 − alpha: renderers' vertex shaders move it (Godot's space.gdshaderinc, the web's
    `swaying`); every other mesh keeps alpha 1 and stays still. Materials are opaque, so
    the alpha is never drawn. ``weights`` gives, per part, one weight or one per vertex."""
    colors = mesh.colors.copy()
    parts = np.array(mesh.face_parts)
    for part, w in weights.items():
        idx = np.unique(mesh.faces[parts == part])
        if not len(idx):
            continue
        w = np.broadcast_to(np.asarray(w, dtype=float), (len(mesh.vertices),))[idx]
        colors[idx, 3] = np.round(255 * (1 - np.clip(w, 0, 1))).astype(np.uint8)
    return Mesh(mesh.vertices, mesh.faces, colors, mesh.face_parts, mesh.uvs)
