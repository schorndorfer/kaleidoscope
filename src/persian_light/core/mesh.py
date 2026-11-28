"""Triangle meshes, as every generator produces them and the glTF exporter consumes them."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from persian_light.core.geometry import Array


@dataclass(frozen=True, eq=False)
class Mesh:
    """Triangle mesh in plan coordinates (metres, z up). Faces are oriented toward the viewer.

    ``face_parts`` names what each face belongs to (e.g. "hood", "vault", "shaft"), so tests
    and tools can pick out parts of a generated object, and so the exporter can give parts
    their own texture (``core.gltf.write_glb``).

    ``uvs`` are texture coordinates in repeats of the part's texture (textures wrap), for
    meshes whose parts are textured; vertex colours remain the untextured fallback.
    """

    vertices: Array  # (n, 3)
    faces: np.ndarray  # (m, 3) int
    colors: np.ndarray  # (n, 4) uint8, sRGB
    face_parts: list[str]
    uvs: Array | None = None  # (n, 2)


def rgba(color: str) -> list[int]:
    """ "#rrggbb" → [r, g, b, 255]."""
    v = int(color.lstrip("#"), 16)
    return [(v >> 16) & 255, (v >> 8) & 255, v & 255, 255]
