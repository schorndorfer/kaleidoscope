import json
import struct

import numpy as np
import pytest
from PIL import Image
from shapely.geometry import Polygon
from shapely.ops import unary_union

from persian_light.core.gltf import with_vertex_color_material
from persian_light.core.space_gltf import VAULT_WALL_INSET, space_scene
from persian_light.persia.columns import ColumnSpec, build_column
from persian_light.persia.glass_hall import (
    HALL_BAYS,
    HALL_COLUMN_ASSET,
    HALL_NICHE,
    HALL_VAULTS_ASSET,
    glass_hall,
)
from persian_light.persia.muqarnas import build_mesh
from persian_light.persia.vaults import build_vaults

CARPETS = ("carpet-a", "carpet-b", "carpet-c")


@pytest.fixture(scope="module")
def hall():
    return glass_hall(("glass-x",), CARPETS)


@pytest.fixture(scope="module")
def gltf(hall):
    meshes = {
        "muqarnas-niche": build_mesh(HALL_NICHE),
        HALL_VAULTS_ASSET: build_vaults(HALL_BAYS, n=4),
        HALL_COLUMN_ASSET: build_column(ColumnSpec(height=HALL_BAYS.spring), segments=8, rows=4),
    }
    textures = {k: Image.new("RGBA", (8, 8), (200, 50, 50, 255)) for k in ("glass-x", *CARPETS)}
    scene = space_scene(hall, meshes, textures)
    glb = with_vertex_color_material(scene.export(file_type="glb"))
    length = struct.unpack_from("<I", glb, 12)[0]
    return scene, json.loads(glb[20 : 20 + length])


def test_every_part_of_the_space_is_a_named_node(gltf, hall):
    _, doc = gltf
    names = {n.get("name") for n in doc["nodes"]}
    assert {"hall/floor", "hall/wall-0", "hall/wall-3", "hall-east-glass"} <= names
    assert {"muqarnas-niche", HALL_VAULTS_ASSET} <= names
    assert {f"column-{i}" for i in range(12)} <= names
    assert {f"carpet-{i}" for i in range(len(hall.carpets))} <= names


def test_vault_tiles_become_textured_nodes(hall):
    meshes = {HALL_VAULTS_ASSET: build_vaults(HALL_BAYS, n=4)}
    tiles = {p: Image.new("RGB", (8, 8), (200, 80, 90)) for p in ("vault", "arch", "soffit")}
    scene = space_scene(hall, meshes, {}, part_textures={HALL_VAULTS_ASSET: tiles})
    glb = with_vertex_color_material(scene.export(file_type="glb"))
    length = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20 : 20 + length])
    names = {n.get("name") for n in doc["nodes"]}
    assert {f"{HALL_VAULTS_ASSET}/{p}" for p in tiles} <= names
    assert HALL_VAULTS_ASSET not in names  # every face is tiled; nothing left untextured


def test_columns_and_carpets_share_meshes(gltf):
    _, doc = gltf
    mesh_of = {n["name"]: n.get("mesh") for n in doc["nodes"] if "name" in n}
    assert len({mesh_of[f"column-{i}"] for i in range(12)}) == 1
    carpet_meshes = {m for k, m in mesh_of.items() if k.startswith("carpet-")}
    assert len(carpet_meshes) == len(CARPETS)


def test_walls_have_their_openings_cut(gltf, hall):
    scene, _ = gltf
    room = hall.room("hall")
    for i in range(4):
        expected = Polygon(room.wall_outline(i))
        holes = [Polygon(r) for o in room.openings.get(i, ()) for r in o.outlines]
        if holes:
            expected = expected.difference(unary_union(holes))
        area = scene.geometry[f"hall/wall-{i}"].area
        if i == 3:  # The plaster covers a narrow margin of the west niche.
            assert 0 < area - expected.area < 0.005 * holes[0].length
        else:
            assert area == pytest.approx(expected.area, rel=1e-6)


def test_surfaces_face_into_the_room(gltf, hall):
    scene, _ = gltf
    floor = scene.geometry["hall/floor"]
    assert np.all(floor.face_normals[:, 1] > 0.99)  # up
    east = scene.geometry["hall/wall-1"]
    plane = hall.room("hall").wall_plane(1)
    assert np.allclose(east.face_normals, plane.normal, atol=1e-9)
    # A hair inside the room, so a neighbour's wall in the same plane never coincides with it
    # (a path tracer would shade both black).
    depth = (east.vertices - np.asarray(plane.origin)) @ np.asarray(plane.normal)
    assert np.allclose(depth, VAULT_WALL_INSET)


def test_materials_are_sane(gltf):
    _, doc = gltf
    materials = doc["materials"]
    for mesh in doc["meshes"]:
        for p in mesh["primitives"]:
            assert "material" in p, mesh.get("name")  # never glTF's black, metallic default
            m = materials[p["material"]]
            assert m["pbrMetallicRoughness"].get("metallicFactor", 1.0) == 0.0
    glass = [m for m in materials if m.get("name", "").startswith("glass-")]
    assert glass and glass[0]["alphaMode"] == "MASK" and glass[0]["doubleSided"]


def test_layout_rides_along_in_extras(gltf, hall):
    _, doc = gltf
    extras = doc["scenes"][0]["extras"]["persian_light"]
    assert extras["id"] == hall.id and extras["views"] and extras["walkable"]


def test_space_is_y_up_in_metres(gltf):
    scene, _ = gltf
    (x0, y0, z0), (x1, y1, z1) = scene.bounds
    assert y0 == pytest.approx(0.0, abs=1e-6) and y1 == pytest.approx(HALL_BAYS.crown(), rel=1e-3)
    assert z1 - z0 == pytest.approx(28.0)  # the hall's length, north–south


def test_a_domes_drum_windows_are_a_ring_of_glass():
    """The drum's glass (one texture wrapped round it, as the viewer draws it) is in the
    file, so engines and path tracers see stained glass, not open holes."""
    from persian_light.core.layout import Layout, Room
    from persian_light.persia.nasir_al_mulk import DOME

    (dx, dz), a = DOME.center, DOME.half
    room = Room(
        "dome",
        ((dx - a, dz - a), (dx + a, dz - a), (dx + a, dz + a), (dx - a, dz + a)),
        DOME.crown,
        dome=DOME,
        dome_glass=("glass-drum",),
    )
    texture = {"glass-drum": Image.new("RGBA", (8, 8), (40, 60, 200, 255))}
    scene = space_scene(Layout(id="d", name="d", rooms=(room,)), {}, texture)
    ring = scene.geometry["dome-drum-glass"]
    radius = np.hypot(ring.vertices[:, 0] - dx, ring.vertices[:, 2] - dz)
    assert np.allclose(radius, radius[0]) and a - 0.1 < radius[0] < a
    assert ring.vertices[:, 1].min() == pytest.approx(DOME.drum_foot)
    assert ring.vertices[:, 1].max() == pytest.approx(DOME.drum_top)
    assert ring.visual.material.name == "glass-glass-drum"
    assert ring.visual.material.alphaMode == "MASK"
    # Faces point into the dome.
    centres = ring.triangles_center
    inward = np.stack([dx - centres[:, 0], np.zeros(len(centres)), dz - centres[:, 2]], axis=1)
    assert (np.einsum("ij,ij->i", ring.face_normals, inward) > 0).all()


def test_generated_surfaces_tile_seamlessly_at_true_scale(gltf):
    """Plaster and paving (core/materials.py) wrap exactly at their edges, keep the plain
    colour's average (so the baked light still holds), and repeat by the metre."""
    from persian_light.core.materials import paving, plaster
    from persian_light.core.space_gltf import MATERIAL_COLORS

    for tile, colour in (
        (plaster(MATERIAL_COLORS["plaster"]), "plaster"),
        (paving(MATERIAL_COLORS["stone"]), "stone"),
    ):
        a = np.asarray(tile.image).astype(float)
        step = np.abs(np.diff(a, axis=0)).mean()
        assert np.abs(a[0] - a[-1]).mean() <= 2 * step + 1  # no seam where it wraps
        h = MATERIAL_COLORS[colour].lstrip("#")
        plain = np.array([int(h[i : i + 2], 16) for i in (0, 2, 4)])
        assert np.abs(a.mean(axis=(0, 1)) - plain).max() < 12
    scene, _ = gltf
    wall = scene.geometry["hall/wall-0"]
    assert wall.visual.material.name == "plaster" and wall.visual.uv is not None
    # UVs are metres over the tile's size: a 2 m tile repeats every 2 m.
    span = np.ptp(wall.vertices, axis=0).max()
    assert np.ptp(wall.visual.uv, axis=0).max() == pytest.approx(span / 2.0, rel=0.01)


def test_plain_colours_are_written_linear():
    """glTF's baseColorFactor is linear: a plain material's sRGB colour is converted, as
    textures and vertex colours are, so flat and textured surfaces match (pl-0md)."""
    from persian_light.core.space_gltf import MATERIAL_COLORS, _plain

    for name, hexcolor in MATERIAL_COLORS.items():
        srgb = np.array([int(hexcolor.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]) / 255
        expected = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
        factor = np.asarray(_plain(name).material.baseColorFactor, dtype=float)[:3]
        factor = factor / 255 if factor.max() > 1 else factor
        assert factor == pytest.approx(expected, abs=1 / 255), name


def test_carpets_can_ride_as_webp(hall):
    """with_webp_textures swaps a carpet's PNG for WebP bytes and keeps the file valid:
    every buffer view inside the binary chunk, and the extension declared required."""
    import io

    from persian_light.core.gltf import with_webp_textures

    textures = {k: Image.new("RGBA", (64, 64), (200, 50, 50, 255)) for k in ("glass-x", *CARPETS)}
    for k in CARPETS:  # a transparent fringe at the top
        textures[k].paste((0, 0, 0, 0), (0, 0, 64, 8))
    meshes = {
        "muqarnas-niche": build_mesh(HALL_NICHE),
        HALL_VAULTS_ASSET: build_vaults(HALL_BAYS, n=4),
        HALL_COLUMN_ASSET: build_column(ColumnSpec(height=HALL_BAYS.spring), segments=8, rows=4),
    }
    glb = with_vertex_color_material(space_scene(hall, meshes, textures).export(file_type="glb"))
    webp = {}
    for k in CARPETS:
        b = io.BytesIO()
        textures[k].save(b, "WEBP", quality=90)
        webp[k] = b.getvalue()
    out = with_webp_textures(glb, webp)
    length = struct.unpack_from("<I", out, 12)[0]
    doc = json.loads(out[20 : 20 + length])
    bin_length, kind = struct.unpack_from("<I4s", out, 20 + length)
    binary = out[28 + length : 28 + length + bin_length]
    assert kind == b"BIN\0" and struct.unpack_from("<I", out, 8)[0] == len(out)
    assert "EXT_texture_webp" in doc["extensionsRequired"]
    for view in doc["bufferViews"]:
        assert view["byteOffset"] % 4 == 0
        assert view["byteOffset"] + view["byteLength"] <= len(binary)
    by_name = {m["name"]: m for m in doc["materials"]}
    for k in CARPETS:
        tex = doc["textures"][by_name[k]["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
        image = doc["images"][tex["extensions"]["EXT_texture_webp"]["source"]]
        view = doc["bufferViews"][image["bufferView"]]
        data = binary[view["byteOffset"] : view["byteOffset"] + view["byteLength"]]
        assert image["mimeType"] == "image/webp" and data == webp[k]
        decoded = Image.open(io.BytesIO(data)).convert("RGBA")
        assert decoded.getpixel((5, 2))[3] == 0 and decoded.getpixel((5, 40))[3] == 255
    # The glass keeps its PNG.
    glass_info = by_name["glass-glass-x"]["pbrMetallicRoughness"]["baseColorTexture"]
    glass = doc["textures"][glass_info["index"]]
    assert "source" in glass and doc["images"][glass["source"]]["mimeType"] == "image/png"
