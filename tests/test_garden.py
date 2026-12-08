import numpy as np
import pytest

from persian_light.core.space_gltf import space_scene
from persian_light.persia.courtyard import courtyard
from persian_light.persia.garden import PLANTING_ASSET, Planting, planting_mesh

TRUNKS = ((0.0, -5.8), (0.0, 5.8), (0.0, -2.233), (0.0, 2.233))


@pytest.fixture(scope="module")
def bed():
    p = Planting(6.15, 13.4, clear_of=TRUNKS)
    return p, planting_mesh(p)


def test_the_planting_stays_inside_the_kerb_and_low(bed):
    p, m = bed
    x, y, z = m.vertices.T
    assert np.abs(x).max() <= p.width / 2 - p.kerb + 1e-6
    assert np.abs(y).max() <= p.length / 2 - p.kerb + 1e-6
    # Low leaves may tip a little under the ground (hidden by it); all below eye level.
    assert z.min() > -0.02 and z.max() < 0.9


def test_a_bed_has_a_hedge_roses_and_border_flowers(bed):
    _, m = bed
    parts = set(m.face_parts)
    assert {"hedge", "rose-leaves", "roses", "flowers", "border-leaves", "stems"} <= parts
    assert len(m.faces) < 40_000  # one mesh per bed, instanced: a budget for the web


def test_nothing_grows_into_the_trees_trunks(bed):
    _, m = bed
    parts = np.array(m.face_parts)
    v = m.vertices[np.unique(m.faces[parts != "hedge"])]
    for t in TRUNKS:
        assert np.hypot(v[:, 0] - t[0], v[:, 1] - t[1]).min() > 0.2


def test_the_hedge_is_a_closed_ring_without_folds(bed):
    """Each hedge section's inner edge keeps going the way the ring goes: at the corners
    the inner edge folded back on itself before the sections were kept clear of them."""
    p, m = bed
    parts = np.array(m.face_parts)
    f = m.faces[parts == "hedge"]
    a, b, c = (m.vertices[f[:, k]] for k in range(3))
    n = np.cross(b - a, c - a)
    flat = np.abs(n[:, 2]) > 0.5 * np.linalg.norm(n, axis=1)  # the hedge's top faces
    assert flat.sum() > 100
    # All wound the same way: a fold turns faces over, against the rest.
    assert min((n[flat, 2] > 0).mean(), (n[flat, 2] < 0).mean()) == 0


def test_every_court_bed_is_planted_in_the_glb():
    layout = courtyard()
    assert {b.planting for b in layout.beds} == {PLANTING_ASSET}
    assert layout.to_json()["beds"][0]["planting"] == PLANTING_ASSET
    p = Planting(layout.beds[0].width, layout.beds[0].length, clear_of=TRUNKS)
    scene = space_scene(layout, {PLANTING_ASSET: planting_mesh(p)}, {})
    nodes = [n for n in scene.graph.nodes_geometry if n.endswith("/planting")]
    assert len(nodes) == len(layout.beds)
    assert {scene.graph[n][1] for n in nodes} == {PLANTING_ASSET}  # one mesh, shared


def test_flowers_sway_and_the_hedge_is_stiff(bed):
    _, m = bed
    parts = np.array(m.face_parts)
    sway = 1 - m.colors[:, 3] / 255

    def of(part):
        return sway[np.unique(m.faces[parts == part])]

    assert (of("hedge") == 0).all()
    assert (of("flowers") > 0.9).all()
    stems = np.unique(m.faces[parts == "stems"])  # stems sway from the foot up
    z = m.vertices[stems, 2]
    assert sway[stems][z < 0.01].max() < 0.05 and sway[stems][z > 0.3].min() > 0.4
