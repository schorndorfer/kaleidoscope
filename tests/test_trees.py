import numpy as np
import pytest
from shapely.geometry import Point

from persian_light.core.space_gltf import space_scene
from persian_light.persia.courtyard import courtyard
from persian_light.persia.trees import ALL_TREES, CYPRESS, DATE_PALM, ORANGE, VARIANTS, tree_mesh


@pytest.mark.parametrize("spec", [CYPRESS, ORANGE, *ALL_TREES])
def test_a_tree_fits_the_crown_the_light_trace_uses(spec):
    """The trace blocks the sun with the crown's ellipsoid, so the leaves must keep close to
    it: none far outside (unshadowed leaves), the crown as wide and as tall as it says."""
    m = tree_mesh(spec)
    parts = np.array(m.face_parts)
    head = ["crown", "leaves", "fruit", "branches", "fronds"]
    v = m.vertices[np.unique(m.faces[np.isin(parts, head)])]
    r = np.hypot(v[:, 0], v[:, 1]) / spec.crown_radius
    y = (v[:, 2] - spec.crown_y) / spec.crown_half_height
    e = np.sqrt(r**2 + y**2)  # 1 on the ellipsoid
    # A palm's arching fronds are no ellipsoid: a looser fit, its shade being light anyway.
    assert e.max() < (1.32 if spec.kind == "palm" else 1.25)
    assert np.percentile(r, 99.5) > 0.9  # as wide as the ellipsoid says
    assert y.max() == pytest.approx(1.0, abs=0.2)
    assert y.min() == pytest.approx(-1.0, abs=0.3)


@pytest.mark.parametrize("spec", [CYPRESS, ORANGE, *ALL_TREES])
def test_a_trees_solid_parts_face_outward(spec):
    """The trunk and the crown's dark heart are closed skins seen from outside (the leaves
    are double-sided diamonds, facing any way)."""
    m = tree_mesh(spec)
    solid = np.isin(np.array(m.face_parts), ["trunk", "crown"])
    a, b, c = (m.vertices[m.faces[solid, k]] for k in range(3))
    normal = np.cross(b - a, c - a)
    area = np.linalg.norm(normal, axis=1)
    out = (a + b + c) / 3
    # From the trunk's axis, which leans: its foot set off, its top on the crown's centre.
    trunk = m.vertices[np.unique(m.faces[np.array(m.face_parts) == "trunk"])]
    foot = trunk[trunk[:, 2] < 1e-6, :2].mean(0)
    in_trunk = np.array(m.face_parts)[solid] == "trunk"
    out[in_trunk, :2] -= np.outer(1 - out[in_trunk, 2] / spec.trunk_height, foot)
    out[:, 2] = 0
    big = area > area.max() * 1e-3  # skip the slivers at the crown's points
    assert (np.einsum("ij,ij->i", normal[big], out[big]) > 0).mean() > 0.97


@pytest.mark.parametrize("spec", ALL_TREES)
def test_a_crown_is_leaves_and_a_fruit_tree_bears_fruit(spec):
    m = tree_mesh(spec)
    parts = np.array(m.face_parts)
    assert (parts == "leaves").sum() >= 2 * 3000  # thousands of leaves, two triangles each
    fruit = {"orange": 30, "pomegranate": 15, "palm": 40}.get(spec.kind, 0)
    assert (parts == "fruit").sum() >= fruit * 32
    if spec.kind in ("orange", "pomegranate"):
        assert (parts == "branches").any()
    if spec.kind == "palm":
        assert (parts == "fronds").any()
    assert len(m.faces) < 20_000  # instanced per variant, but still a budget for the web


def test_the_court_has_cypresses_fruit_trees_and_palms():
    layout = courtyard()
    kinds = [t.kind for t in layout.trees]
    assert kinds.count("cypress") == 8 and kinds.count("orange") == 4
    assert kinds.count("pomegranate") == 4 and kinds.count("palm") == 4
    for t in layout.trees:
        if t.kind == "palm":  # in the paving by the pool, clear of its rim
            assert not any(b.footprint.contains(Point(t.center)) for b in layout.beds)
            rim = layout.pools[0].footprint
            assert rim.distance(Point(t.center)) == pytest.approx(1.0, abs=0.01)
            continue
        if t.kind == "pomegranate":  # the fruit tree nearer the cross path
            assert abs(t.center[1]) < 8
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
    meshes = {spec.asset: tree_mesh(spec) for spec in ALL_TREES}
    scene = space_scene(layout, meshes, {})
    nodes = [n for n in scene.graph.nodes_geometry if n.startswith("tree-")]
    assert len(nodes) == len(layout.trees)
    # One mesh per variant, shared by every tree of that variant; every variant used.
    assert {scene.graph[n][1] for n in nodes} == {spec.asset for spec in ALL_TREES}


def test_neighbouring_trees_differ_and_each_crown_matches_its_variant():
    """No two trees side by side in a bed are the same variant, and each tree's crown (what
    the light trace uses) is its variant's own size."""
    layout = courtyard()
    by_asset = {spec.asset: spec for spec in ALL_TREES}
    trees = layout.trees
    beds = [t for t in trees if t.kind != "palm"]
    for a, b in zip(
        beds[::2], beds[1::2], strict=True
    ):  # each bed's two cypresses, then its two fruit trees
        assert a.asset != b.asset
    for t in trees:
        spec = by_asset[t.asset]
        assert (t.crown_radius, t.crown_y, t.crown_half_height) == (
            spec.crown_radius,
            spec.crown_y,
            spec.crown_half_height,
        )
    heights = {round(t.top, 2) for t in trees if t.kind == "cypress"}
    assert len(heights) == VARIANTS  # they really differ


def test_a_leaning_trunk_still_meets_its_upright_crown():
    for spec in ALL_TREES:
        m = tree_mesh(spec)
        trunk = m.vertices[np.unique(m.faces[np.array(m.face_parts) == "trunk"])]
        foot, top = trunk[trunk[:, 2] < 1e-6], trunk[trunk[:, 2] > spec.trunk_height - 1e-6]
        assert np.allclose(top[:, :2].mean(0), 0, atol=1e-9)  # the crown's centre
        assert np.hypot(*foot[:, :2].mean(0)) == pytest.approx(
            spec.trunk_height * np.tan(spec.lean)
        )


@pytest.mark.parametrize("spec", ALL_TREES)
def test_leaves_sway_and_trunks_stand_still(spec):
    """Sway rides in the vertex colours' alpha (1 − alpha: how freely the wind moves it):
    the leaves move, the trunk and branches don't, and nothing else is touched."""
    m = tree_mesh(spec)
    parts = np.array(m.face_parts)
    sway = 1 - m.colors[:, 3] / 255

    def of(part):
        return sway[np.unique(m.faces[parts == part])]

    assert of("leaves").min() > 0.3 and of("leaves").max() <= 1.0
    assert (of("trunk") == 0).all()
    if spec.kind == "orange":
        assert (of("branches") == 0).all() and (of("fruit") > 0).all()
    if spec.kind == "cypress":  # a cypress moves most at its top
        leaves = np.unique(m.faces[parts == "leaves"])
        z = m.vertices[leaves, 2]
        assert (
            sway[leaves][z > np.percentile(z, 90)].mean()
            > sway[leaves][z < np.percentile(z, 10)].mean() + 0.3
        )


def test_a_date_palms_trunk_has_character():
    """A date palm's trunk (owner, 9 Dec 2026) is a near-even column, not a cone: clad in
    the boots of old fronds (its surface stepping in and out, darker in the grooves), flared
    into roots at the ground, and ringed under the crown by cut stubs."""
    m = tree_mesh(DATE_PALM)
    parts = np.array(m.face_parts)
    idx = np.unique(m.faces[parts == "trunk"])
    v, c = m.vertices[idx], m.colors[idx, :3].astype(float)
    H, r = DATE_PALM.trunk_height, DATE_PALM.trunk_radius
    off = np.outer(1 - v[:, 2] / H, v[v[:, 2] < 1e-6, :2].mean(0))  # the lean
    rad = np.hypot(*(v[:, :2] - off).T)
    mid = (v[:, 2] > 3) & (v[:, 2] < 6)
    assert np.ptp(rad[mid]) > 0.2 * r  # the boots step in and out (more than the bow)
    assert c[mid].std(0).mean() > 8  # light boot tops, dark grooves
    assert rad[v[:, 2] < 0.05].max() > 1.4 * r  # the roots' flare
    upper = (v[:, 2] > 0.8 * H) & (v[:, 2] < 0.95 * H)
    assert np.median(rad[upper]) > 0.75 * np.median(rad[mid])  # a column, hardly tapering
    assert (parts == "stubs").sum() >= 12 * 10
