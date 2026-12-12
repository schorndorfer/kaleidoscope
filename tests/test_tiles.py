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


def test_the_hall_vaults_are_painted_flowers_and_patterned_brick():
    """The Glass Hall's vaults (pl-51j.2): a painted floral field, pale, mostly rose among
    its colours, wrapping seamlessly; under the arches, cream brick with blue-glazed bricks
    picking out a pattern, also wrapping."""
    import numpy as np

    from persian_light.persia.glass_hall import HALL_BAYS
    from persian_light.persia.vaults import vault_tiles

    d = vault_tiles(HALL_BAYS)
    assert d["vault"].motif == "floral" and d["soffit"].motif == "brick"
    two = np.asarray(render_tile(d["vault"], (2, 1)), float)
    n = two.shape[1] // 2
    assert np.abs(two[:, :n] - two[:, n:]).mean() < 2  # wraps: both repeats alike
    assert two.mean() > 150  # pale ground, so the glass's light shows
    rose = (two[..., 0] > two[..., 2] + 40) & (two[..., 1] < 150)
    blue = two[..., 2] > two[..., 0] + 40
    assert rose.mean() > blue.mean() > 0.005  # rose leads; some blue
    brick = np.asarray(render_tile(d["soffit"]), float)
    glazed = brick[..., 2] > brick[..., 0] + 30
    assert 0.05 < glazed.mean() < 0.4  # a pattern picked out, not a blue wall


def test_the_hall_walls_are_brick_below_and_pink_plaster_above():
    """The Glass Hall's wall texture (pl-51j.4), standing before it: a pale skirting at the
    foot, buff brick up to the springing, a rose tile frieze there, pink plaster above; it
    wraps along the wall, and is taller than any wall, so nothing repeats up it."""
    import numpy as np

    from persian_light.persia.glass_hall import HALL_BAYS, glass_hall
    from persian_light.persia.haft_rangi import render_hall_wall

    along, up, k = 2.32, 8.0, 256
    a = np.asarray(render_hall_wall(HALL_BAYS.spring, along, up, k), float)
    H = a.shape[0]

    def row(metres):
        return a[int(H - metres * k)]

    brick, plaster = row(2.0).mean(0), row(5.5).mean(0)
    assert brick[0] > brick[2] + 30  # buff: warm
    assert plaster[0] > plaster[1] + 25 and plaster[0] > plaster[2] + 25  # pink
    band = a[int(H - 2.1 * k) : int(H - 2.0 * k)].sum(-1)
    assert np.ptp(band) > 60  # buff bricks in paler joints, not a flat colour
    assert np.abs(a[:, 0] - a[:, -1]).mean() < 25  # wraps along the wall
    room = glass_hall(("hall-8fold-shiraz",)).rooms[0]
    assert room.wall_texture == "hall-wall"
    assert max(y for i in range(4) for _, y in room.wall_outline(i)) < up


def test_glazed_parts_are_glossier_than_brick():
    """A textured part is glazed tile (rougness 0.6, which Godot's space.gd gives a sheen and
    a glint) unless named matte, as the hall's brick soffits are."""
    from persian_light.core.gltf import GLAZED_ROUGHNESS, MATTE_ROUGHNESS, to_trimeshes
    from persian_light.persia.glass_hall import HALL_BAYS
    from persian_light.persia.vaults import build_vaults, matte_parts, vault_tiles

    textures = {p: render_tile(d) for p, d in vault_tiles(HALL_BAYS).items()}
    pieces = dict(to_trimeshes(build_vaults(HALL_BAYS), textures, matte_parts(HALL_BAYS)))
    rough = {p: pieces[p].visual.material.roughnessFactor for p in textures}
    assert matte_parts(HALL_BAYS) == ("soffit",)
    assert rough == {"vault": GLAZED_ROUGHNESS, "arch": GLAZED_ROUGHNESS, "soffit": MATTE_ROUGHNESS}


def test_spandrels_repeat_once_per_bay_and_leave_returns_plain():
    from persian_light.persia.glass_hall import BAY_SPAN, FACE_HEIGHT, hall_masonry
    from persian_light.persia.haft_rangi import render_spandrels
    from persian_light.persia.windows import GLASS_HALL_PANEL

    mesh = hall_masonry()
    front = np.array(mesh.face_parts) == "spandrel"
    assert np.array_equal(front, np.ptp(mesh.vertices[mesh.faces, 0], axis=1) == 0)
    indices = mesh.faces[front]
    coords = mesh.vertices[indices]
    uv = mesh.uvs[indices]
    assert np.allclose(uv[:, :, 1] * FACE_HEIGHT, coords[:, :, 2])
    centre = -coords[:, :, 1] + (0.5 - uv[:, :, 0]) * BAY_SPAN
    assert np.allclose(np.ptp(centre, axis=1), 0)
    windows = GLASS_HALL_PANEL.windows
    assert set(np.round(centre.ravel(), 6)) == {w.center_x for w in windows}

    img = np.asarray(render_spandrels(windows[0], BAY_SPAN, FACE_HEIGHT, ppm=128))
    blue = img[:, :, 2] > img[:, :, 0]
    spring = round(128 * (FACE_HEIGHT - windows[0].spring))
    assert not blue[spring:].any()
    for side in np.hsplit(blue[:spring], 2):
        assert side.mean() > 0.05
