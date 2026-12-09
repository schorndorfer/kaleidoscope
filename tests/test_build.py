"""The build steps any world can call (core/build.py, core/shapes.py, pl-8xw.6), with nothing
of Persia's: a shed with one beam."""

import json

import numpy as np
import pytest
import trimesh

from persian_light.core.build import write_ambience, write_layout, write_space, write_surfaces
from persian_light.core.frame import as_placed, to_engine
from persian_light.core.layout import Layout, PlacedMesh, Room, View
from persian_light.core.materials import value_noise
from persian_light.core.mesh import Mesh
from persian_light.core.shapes import ball, limb, with_sway

FLOOR = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0))
SHED = Layout(
    "shed",
    "Shed",
    rooms=(Room("room", FLOOR, 2.5),),
    objects=(PlacedMesh("beam", (0.0, 0.0, 0.0)),),
    views=(View("door", "Door", (1.0, 1.6, 1.0), (3.0, 1.6, 2.0)),),
)


def beam():
    """From 2 m north to 2.5 m north, 2 m up. A placed mesh's plan y runs south."""
    v, f = limb(np.array([1.0, -2.0, 2.0]), np.array([3.0, -2.5, 2.0]), 0.1, 0.1)
    return Mesh(v, f, np.full((len(v), 4), 255, np.uint8), ["beam"] * len(f))


def test_a_space_goes_out_whole(tmp_path):
    layout = to_engine(SHED)
    data, entries = write_layout(tmp_path, layout)
    space = write_space(tmp_path, layout, data, {"beam": beam()}, {})
    assert [(e["kind"], e["id"]) for e in [*entries, space]] == [
        ("impulse-response", "shed-ir"),
        ("layout", "shed"),
        ("space", "shed-space"),
    ]
    assert all((tmp_path / e["path"]).is_file() for e in [*entries, space])
    written = json.loads((tmp_path / "layouts/shed.json").read_text())
    assert written["acoustics"]["rooms"]["room"]["impulse_response"] == "shed-ir"
    scene = trimesh.load(tmp_path / space["path"])
    assert {"room/floor", "room/ceiling", "beam"} <= set(scene.graph.nodes_geometry)
    # North is -z to the renderers, for the placed mesh as for the room.
    lo, hi = scene.bounds
    assert (lo[2], hi[2]) == pytest.approx((-3, 0), abs=0.02)
    z = trimesh.load(tmp_path / space["path"]).geometry["beam"].vertices[:, 2]
    assert -2.7 < z.min() < z.max() < -1.8


def test_only_placed_meshes_are_reflected():
    mesh = beam()
    assert as_placed(SHED, "tree", mesh) is mesh
    assert not np.allclose(as_placed(SHED, "beam", mesh).vertices, mesh.vertices)


def test_sounds_and_surfaces_need_only_a_folder(tmp_path):
    entries = write_ambience(tmp_path) + write_surfaces(tmp_path)
    assert {e["kind"] for e in entries} == {"sound", "surface"}
    assert all((tmp_path / e["path"]).is_file() for e in entries)


def test_shapes():
    v, f = ball()
    assert np.allclose(np.linalg.norm(v, axis=1), 1)
    assert trimesh.Trimesh(v, f).is_watertight
    v, _ = limb(np.zeros(3), np.array([0.0, 0.0, 2.0]), 0.5, 0.25)
    assert np.allclose(np.linalg.norm(v[:, :2], axis=1), [0.5] * 6 + [0.25] * 6)


def test_sway_is_carried_in_the_colours_alpha():
    swayed = with_sway(beam(), {"beam": 0.5, "absent": 1.0})
    assert set(swayed.colors[:, 3]) == {128}


def test_value_noise_fills_its_shape():
    n = value_noise((20, 30), 5.0, np.random.default_rng(1))
    assert n.shape == (20, 30)
    assert 0 <= n.min() < n.max() <= 1
