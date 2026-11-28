"""glTF (binary .glb) export for meshes generated in plan coordinates.

The core works in plan coordinates (metres, z up, niche opening toward +y). glTF is
y up, so we rotate −90° about x: plan (x, y, z) → glTF (x, z, −y). A niche therefore opens
toward glTF −z, which in the world convention (north = +z) means it faces south.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
import trimesh

from persian_light.core.mesh import Mesh

PLAN_TO_GLTF = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])


def srgb_to_linear_u8(rgba: np.ndarray) -> np.ndarray:
    """glTF vertex colours are linear; convert from sRGB, keeping alpha."""
    c = rgba[:, :3].astype(float) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    out = rgba.copy()
    out[:, :3] = np.round(lin * 255).astype(np.uint8)
    return out


def vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Area-weighted vertex normals (vertices are not shared across cells, so creases stay)."""
    v = vertices[faces]
    fn = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])  # length = 2 × area
    out = np.zeros_like(vertices)
    for k in range(3):
        np.add.at(out, faces[:, k], fn)
    length = np.linalg.norm(out, axis=1, keepdims=True)
    # A vertex touching only zero-area triangles (where a surface tapers to a point) has no
    # direction of its own; give it "up" rather than dividing by zero.
    return np.where(length > 0, out / np.where(length > 0, length, 1.0), [0.0, 1.0, 0.0])


def to_trimesh(mesh: Mesh) -> trimesh.Trimesh:
    verts = mesh.vertices @ PLAN_TO_GLTF.T
    return trimesh.Trimesh(
        vertices=verts,
        faces=mesh.faces,
        vertex_normals=vertex_normals(verts, mesh.faces),
        vertex_colors=srgb_to_linear_u8(mesh.colors),
        process=False,  # keep per-cell vertices so creases stay sharp
    )


def write_glb(mesh: Mesh, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    glb = to_trimesh(mesh).export(file_type="glb", include_normals=True)
    path.write_bytes(with_vertex_color_material(glb))


# Primitives coloured per vertex get this material. Without one, glTF's default applies,
# which is fully metallic (metallicFactor 1) and renders black without an environment.
VERTEX_COLOR_MATERIAL = {
    "name": "vertex-colour",
    "pbrMetallicRoughness": {
        "baseColorFactor": [1, 1, 1, 1],
        "metallicFactor": 0.0,
        "roughnessFactor": 0.85,
    },
    "doubleSided": True,  # muqarnas cells and vault arches are seen from both sides
}


def with_vertex_color_material(glb: bytes) -> bytes:
    """Give every primitive that has COLOR_0 but no material a matte, double-sided one."""
    length = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20 : 20 + length])
    rest = glb[20 + length :]
    targets = [
        p
        for m in doc.get("meshes", [])
        for p in m["primitives"]
        if "COLOR_0" in p["attributes"] and "material" not in p
    ]
    if not targets:
        return glb
    materials = doc.setdefault("materials", [])
    index = len(materials)
    materials.append(VERTEX_COLOR_MATERIAL)
    for p in targets:
        p["material"] = index
    chunk = json.dumps(doc, separators=(",", ":")).encode()
    chunk += b" " * (-len(chunk) % 4)  # JSON chunks are padded with spaces to 4 bytes
    total = 12 + 8 + len(chunk) + len(rest)
    header = struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(chunk), b"JSON")
    return header + chunk + rest
