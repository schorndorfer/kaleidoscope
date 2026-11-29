import json
import struct

import numpy as np
import pytest
from PIL import Image
from shapely.geometry import Polygon

from persian_light.core.bays import arch_rise
from persian_light.core.gltf import write_glb
from persian_light.persia.glass_hall import HALL_NICHE
from persian_light.persia.iwan import IwanSpec, build_iwan, dims, iwan_tiles
from persian_light.persia.muqarnas import MuqarnasSpec, build_mesh, opening_outline

SPEC = IwanSpec(HALL_NICHE)


@pytest.fixture(scope="module")
def iwan():
    return build_iwan(SPEC, n=24)


def _area(mesh, part):
    tri = mesh.vertices[mesh.faces[np.array(mesh.face_parts) == part]]
    return float(
        np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum() / 2
    )


def _normals(mesh, part):
    tri = mesh.vertices[mesh.faces[np.array(mesh.face_parts) == part]]
    return np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), tri.mean(axis=1)


@pytest.mark.parametrize("hood", [HALL_NICHE, MuqarnasSpec(), MuqarnasSpec(radius=1.5, spring=2.4)])
def test_the_arch_clears_every_step_of_the_hood(hood):
    spec = IwanSpec(hood)
    d = dims(spec)
    for x, z in opening_outline(build_mesh(hood)):
        assert z <= d.spring + arch_rise(spec.span, x) - spec.clearance + 1e-9
    assert d.spring <= d.apex < d.roof < d.top  # the pishtaq rises above the roofline


def test_tympanum_fills_the_arch_round_the_hoods_opening(iwan):
    d = dims(SPEC)
    xs = np.linspace(-SPEC.half, SPEC.half, 24 + 1)
    arch = Polygon(
        [(-SPEC.half, 0), *[(x, d.spring + arch_rise(SPEC.span, x)) for x in xs], (SPEC.half, 0)]
    )
    opening = Polygon(opening_outline(build_mesh(SPEC.hood)))
    assert _area(iwan, "tympanum") == pytest.approx(arch.difference(opening).area, rel=1e-6)
    tym = iwan.vertices[np.unique(iwan.faces[np.array(iwan.face_parts) == "tympanum"])]
    assert np.allclose(tym[:, 1], 0.0)  # in the hood's opening plane


def test_pishtaq_face_is_its_rectangle_less_the_arch(iwan):
    d = dims(SPEC)
    xs = np.linspace(-SPEC.half, SPEC.half, 24 + 1)
    arch = Polygon(
        [(-SPEC.half, 0), *[(x, d.spring + arch_rise(SPEC.span, x)) for x in xs], (SPEC.half, 0)]
    )
    width = SPEC.span + 2 * SPEC.frame
    assert _area(iwan, "pishtaq") == pytest.approx(width * d.top - arch.area, rel=1e-6)
    n, _ = _normals(iwan, "pishtaq")
    assert (n[:, 1] > 0).all()  # facing out of the iwan, toward whoever approaches


def test_vault_and_reveal_are_seen_from_below_and_inside(iwan):
    for part in ("vault", "reveal"):
        n, c = _normals(iwan, part)
        arched = c[:, 2] > dims(SPEC).spring + 0.05
        assert (n[arched, 2] < 0).all(), part


def test_the_shell_closes_the_iwan_from_behind_and_above(iwan):
    v = iwan.vertices
    hood = build_mesh(SPEC.hood).vertices
    shell = v[np.unique(iwan.faces[np.array(iwan.face_parts) == "shell"])]
    lo, hi = shell.min(axis=0), shell.max(axis=0)
    assert (hood >= lo - 1e-9).all() and (hood <= hi + 1e-9).all()  # the hood is inside it
    n, c = _normals(iwan, "shell")
    # The pishtaq's back, where the block doesn't cover it (above the roof, and its wings
    # either side of the block), faces backward; everything else faces out of the block.
    back = np.isclose(c[:, 1], SPEC.depth)
    assert back.any() and (n[back, 1] < 0).all()
    middle = np.array([0.0, (lo[1] + SPEC.depth) / 2, dims(SPEC).roof / 2])
    assert (np.einsum("ij,ij->i", n[~back], c[~back] - middle) > 0).all()


def test_reveal_repeats_once_across_its_thickness(iwan):
    parts = np.array(iwan.face_parts)
    uv = iwan.uvs[np.unique(iwan.faces[parts == "reveal"])]
    assert uv[:, 0].min() == pytest.approx(-0.5) and uv[:, 0].max() == pytest.approx(0.5)
    assert iwan_tiles(SPEC)["reveal"].period == SPEC.pishtaq_thickness


def test_iwan_glb_has_a_textured_primitive_per_tiled_part(tmp_path, iwan):
    textures = {p: Image.new("RGB", (8, 8)) for p in iwan_tiles(SPEC)}
    write_glb(iwan, tmp_path / "iwan.glb", textures)
    glb = (tmp_path / "iwan.glb").read_bytes()
    length = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20 : 20 + length])
    prims = [p for m in doc["meshes"] for p in m["primitives"]]
    textured = [p for p in prims if "TEXCOORD_0" in p["attributes"]]
    assert len(textured) == 4 and len(prims) == 5  # + jambs and shell, vertex-coloured
