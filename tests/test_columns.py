import numpy as np
import pytest

from persian_light.core.gltf import vertex_normals
from persian_light.persia.columns import ColumnSpec, build_column, shaft_radius

SPEC = ColumnSpec()


@pytest.fixture(scope="module")
def mesh():
    return build_column(SPEC)


def faces_of(mesh, part):
    return mesh.faces[np.array([p == part for p in mesh.face_parts])]


def test_shaft_never_exceeds_its_radius_so_a_cylinder_can_stand_in_for_it():
    theta, z = np.meshgrid(np.linspace(0, 2 * np.pi, 360), np.linspace(1, 3.5, 50))
    r = shaft_radius(SPEC, theta, z)
    assert r.max() == pytest.approx(SPEC.radius)
    assert r.min() == pytest.approx(SPEC.radius * (1 - SPEC.flute_depth))


def test_flutes_spiral_as_the_shaft_rises():
    theta = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    deepest = [theta[np.argmin(shaft_radius(SPEC, theta, np.full_like(theta, z)))] for z in (1, 2)]
    expected = 2 * np.pi * SPEC.turns_per_metre  # the whole shaft turns this much per metre
    turned = (deepest[1] - deepest[0]) % (2 * np.pi / SPEC.flutes)
    assert turned == pytest.approx(expected % (2 * np.pi / SPEC.flutes), abs=0.01)


def test_column_reaches_the_springing_with_a_block_wide_enough_for_the_arches(mesh):
    v = mesh.vertices
    assert v[:, 2].min() == pytest.approx(0.0) and v[:, 2].max() == pytest.approx(SPEC.height)
    top = v[faces_of(mesh, "abacus").ravel()]
    assert np.abs(top[:, :2]).max() == pytest.approx(SPEC.abacus_width / 2)
    assert SPEC.abacus_width > 0.5  # the vault arches are 0.5 m wide


def test_shaft_faces_point_outward(mesh):
    tri = mesh.vertices[faces_of(mesh, "shaft")]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    out = tri.mean(axis=1) * [1, 1, 0]
    assert (np.einsum("ij,ij->i", n, out) > 0).all()


def test_no_vertex_normal_is_nan(mesh):
    assert np.isfinite(vertex_normals(mesh.vertices, mesh.faces)).all()


def test_vertex_normals_survive_zero_area_triangles():
    verts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [2, 2, 2]], dtype=float)
    faces = np.array([[0, 1, 2], [3, 3, 3]])  # the second triangle has no area
    n = vertex_normals(verts, faces)
    assert np.isfinite(n).all() and np.allclose(n[3], [0, 1, 0])


def test_the_capital_is_carved_with_acanthus_leaves():
    """The capital (pl-51j.3) is carved: round it, near its top, the surface swells and
    sinks leaf by leaf (two tiers of eight), its tips standing proud of the plain bell; the
    collar's rings stand proud of the shaft; and it stays under the block it carries."""
    import math

    import numpy as np

    s = ColumnSpec()
    m = build_column(s)
    parts = np.array(m.face_parts)
    v = m.vertices[np.unique(m.faces[parts == "capital"])]
    r = np.hypot(v[:, 0], v[:, 1])
    h = v[:, 2] - s.shaft_top
    band = (h > 0.25) & (h < 0.3)  # across the leaves, below where they curl
    theta = np.arctan2(v[band, 1], v[band, 0])
    order = np.argsort(theta)
    ring = r[band][order]
    swings = np.sum(np.diff(np.sign(ring - ring.mean())) != 0)
    assert swings >= 2 * 8  # in and out, leaf by leaf, all round
    assert np.ptp(ring) > 0.05 * s.radius
    collar = (h > 0.015) & (h < 0.035)
    assert r[collar].max() > 1.05 * s.radius
    assert r.max() < s.abacus_width / 2 * math.sqrt(2)  # within the block's corners
    shades = m.colors[np.unique(m.faces[parts == "capital"])][:, 0]
    assert np.ptp(shades) > 30  # hollows dark, leaf tips light
