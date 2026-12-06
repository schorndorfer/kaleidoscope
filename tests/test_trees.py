import numpy as np
import pytest
from shapely.geometry import Point

from persian_light.core.space_gltf import space_scene
from persian_light.persia.courtyard import courtyard
from persian_light.persia.trees import CYPRESS, ORANGE, tree_mesh


@pytest.mark.parametrize("spec", [CYPRESS, ORANGE])
def test_a_tree_fits_the_crown_the_light_trace_uses(spec):
    """The trace blocks the sun with the crown's ellipsoid, so the mesh must keep close to
    it: no foliage far outside (unshadowed leaves) and the crown filling most of it."""
    m = tree_mesh(spec)
    parts = np.array(m.face_parts)
    idx = np.unique(m.faces[parts == "crown"])
    v = m.vertices[idx]
    r = np.hypot(v[:, 0], v[:, 1]) / spec.crown_radius
    y = (v[:, 2] - spec.crown_y) / spec.crown_half_height
    e = np.sqrt(r**2 + y**2)  # 1 on the ellipsoid
    assert e.max() < 1.25
    assert r.max() > 0.9  # as wide as the ellipsoid says
    assert v[:, 2].min() == pytest.approx(spec.crown_y - spec.crown_half_height)
    assert v[:, 2].max() == pytest.approx(spec.crown_y + spec.crown_half_height)


@pytest.mark.parametrize("spec", [CYPRESS, ORANGE])
def test_a_trees_faces_point_outward(spec):
    m = tree_mesh(spec)
    a, b, c = (m.vertices[m.faces[:, k]] for k in range(3))
    normal = np.cross(b - a, c - a)
    area = np.linalg.norm(normal, axis=1)
    out = (a + b + c) / 3
    out[:, 2] = 0
    big = area > area.max() * 1e-3  # skip the slivers at the crown's points
    assert (np.einsum("ij,ij->i", normal[big], out[big]) > 0).mean() > 0.99


def test_the_court_has_cypresses_and_orange_trees_in_its_beds():
    layout = courtyard()
    kinds = [t.kind for t in layout.trees]
    assert kinds.count("cypress") == 8 and kinds.count("orange") == 8
    for t in layout.trees:
        bed = next(b for b in layout.beds if b.footprint.contains(Point(t.center)))
        # The crown stands clear of the kerb's edge at the bed's ends (the cypresses).
        assert bed.footprint.contains(Point(t.center).buffer(t.trunk_radius * 2))
    # Mirror-symmetric about the pool's axis and the cross path, as the garden is.
    xs = sorted({t.center[0] for t in layout.trees})
    zs = sorted(t.center[1] for t in layout.trees)
    assert np.allclose(np.add(xs, xs[::-1]), xs[0] + xs[-1])
    assert np.allclose(zs, [-z for z in zs[::-1]])


def test_trees_ride_in_the_layout_json_and_the_glb():
    layout = courtyard()
    data = layout.to_json()
    assert len(data["trees"]) == len(layout.trees)
    assert {"crown_radius", "crown_half_height", "density", "asset"} <= data["trees"][0].keys()
    meshes = {CYPRESS.asset: tree_mesh(CYPRESS), ORANGE.asset: tree_mesh(ORANGE)}
    scene = space_scene(layout, meshes, {})
    nodes = [n for n in scene.graph.nodes_geometry if n.startswith("tree-")]
    assert len(nodes) == len(layout.trees)
    # One mesh per kind, shared by every tree of that kind.
    assert {scene.graph[n][1] for n in nodes} == {CYPRESS.asset, ORANGE.asset}
