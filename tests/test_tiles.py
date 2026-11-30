import json
import struct

import numpy as np
import pytest
from PIL import Image

from persian_light.core.bays import BayGrid
from persian_light.core.gltf import write_glb
from persian_light.persia.tiles import TileDesign, palette_rgb, render_tile
from persian_light.persia.vaults import build_vaults, vault_tiles

DESIGN = TileDesign("4.8.8", 62, "qajar-rose", period=0.5, px_per_m=128)
GRID = BayGrid(xs=(-3.0, 1.0, 5.0), zs=(0.0, 3.0, 6.0, 9.0), spring=4.0)


def test_one_repeat_is_one_period_square():
    img = render_tile(DESIGN)
    assert img.mode == "RGB"
    assert img.size == (DESIGN.period_px, DESIGN.period_px) == (64, 64)
    assert render_tile(DESIGN, (3, 2)).size == (192, 128)


def test_tile_repeats_without_a_seam():
    """Two repeats side by side, rendered at once, match one repeat laid twice."""
    one = np.asarray(render_tile(DESIGN)).astype(int)
    two = np.asarray(render_tile(DESIGN, (2, 2))).astype(int)
    laid = np.tile(one, (2, 2, 1))
    assert np.abs(two - laid).mean() < 1.0
    # Across the wrap the image is as continuous as it is inside: the jump from the last
    # column back to the first is no bigger than typical neighbouring columns.
    inner = np.abs(np.diff(one, axis=1)).mean()
    wrap = np.abs(one[:, 0] - one[:, -1]).mean()
    assert wrap < 3 * inner


def test_tile_shows_its_palette():
    img = np.asarray(render_tile(TileDesign("4.8.8", 62, "qajar-rose", period=1.0, px_per_m=128)))
    pixels = img.reshape(-1, 3).astype(int)
    for role in ("corners", "ground", "rosette", "small"):
        colour = np.array(palette_rgb("qajar-rose")[role])
        near = np.abs(pixels - colour).max(axis=1) < 24  # the glaze varies a little
        assert near.mean() > 0.01, role


def test_tiles_need_a_square_lattice():
    with pytest.raises(ValueError, match="square lattice"):
        render_tile(TileDesign("6.6.6", 62, "qajar-rose", period=0.5))


def test_vault_uvs_measure_distance_along_the_surface_from_each_crown():
    mesh = build_vaults(GRID, n=8)
    period = vault_tiles(GRID)["vault"].period
    assert mesh.uvs is not None and mesh.uvs.shape == (len(mesh.vertices), 2)
    parts = np.array(mesh.face_parts)
    vault_verts = np.unique(mesh.faces[parts == "vault"])
    # Each bay's crown (its highest point) is at texture (0, 0): a star sits there.
    crowns = vault_verts[np.isclose(mesh.vertices[vault_verts, 2], GRID.crown())]
    assert len(crowns) == len(GRID.bays())
    np.testing.assert_allclose(mesh.uvs[crowns], 0.0, atol=1e-9)
    # Along a grid line, a step in texture space times the period is the distance on the
    # surface (the first bay's vertices come first, in rows of n + 1).
    row = slice(0, 9)
    steps = np.linalg.norm(np.diff(mesh.vertices[row], axis=0), axis=1)
    np.testing.assert_allclose(np.diff(mesh.uvs[row, 0]) * period, steps)


def test_soffit_uvs_span_one_repeat_across_the_arch():
    mesh = build_vaults(GRID, n=8)
    parts = np.array(mesh.face_parts)
    soffit = np.unique(mesh.faces[parts == "soffit"])
    assert mesh.uvs is not None
    np.testing.assert_allclose(sorted(set(np.round(mesh.uvs[soffit, 0], 9))), [-0.5, 0.5])


def test_vaults_need_an_even_grid():
    with pytest.raises(ValueError, match="even"):
        build_vaults(GRID, n=7)


def _glb_json(path):
    glb = path.read_bytes()
    length = struct.unpack_from("<I", glb, 12)[0]
    return json.loads(glb[20 : 20 + length])


def test_textured_parts_export_as_their_own_textured_primitives(tmp_path):
    mesh = build_vaults(GRID, n=4)
    textures = {p: Image.new("RGB", (8, 8), (200, 80, 90)) for p in ("vault", "arch", "soffit")}
    write_glb(mesh, tmp_path / "v.glb", textures)
    doc = _glb_json(tmp_path / "v.glb")
    prims = [p for m in doc["meshes"] for p in m["primitives"]]
    assert len(prims) == 3
    for p in prims:
        assert "TEXCOORD_0" in p["attributes"] and "COLOR_0" not in p["attributes"]
        assert "baseColorTexture" in doc["materials"][p["material"]]["pbrMetallicRoughness"]
    assert len(doc["images"]) == 3
    assert "samplers" not in doc or all("wrapS" not in s for s in doc["samplers"])  # repeats
    assert sum(doc["accessors"][p["indices"]]["count"] for p in prims) == 3 * len(mesh.faces)


def test_untextured_parts_keep_their_vertex_colours(tmp_path):
    mesh = build_vaults(GRID, n=4)
    write_glb(mesh, tmp_path / "plain.glb")
    plain = _glb_json(tmp_path / "plain.glb")
    (prim,) = [p for m in plain["meshes"] for p in m["primitives"]]
    assert "COLOR_0" in prim["attributes"]

    write_glb(mesh, tmp_path / "some.glb", {"soffit": Image.new("RGB", (8, 8))})
    some = _glb_json(tmp_path / "some.glb")
    prims = [p for m in some["meshes"] for p in m["primitives"]]
    assert sorted("COLOR_0" in p["attributes"] for p in prims) == [False, True]


def test_glaze_is_the_same_on_every_build():
    """Crazing and pooling are seeded from the design itself, so a texture comes out the
    same in every process (Python's own string hashing changes from run to run)."""
    import subprocess
    import sys

    code = (
        "import numpy as np; from persian_light.persia.build import _vault_textures; "
        "print(int(np.asarray(_vault_textures()['soffit']).astype(np.int64).sum()))"
    )
    runs = {
        subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        ).stdout
        for _ in range(2)
    }
    assert len(runs) == 1
