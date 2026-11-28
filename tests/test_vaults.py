import numpy as np
import pytest

from persian_light.core.bays import ARCH_RADIUS, BayGrid, arch_rise
from persian_light.persia.vaults import build_vaults

GRID = BayGrid(xs=(-3.0, 1.0, 5.0), zs=(0.0, 3.0, 6.0, 9.0), spring=4.0)


def test_pointed_arch_springs_from_zero_and_peaks_at_the_middle():
    span = 4.0
    assert arch_rise(span, -span / 2) == pytest.approx(0.0, abs=1e-9)
    assert arch_rise(span, span / 2) == pytest.approx(0.0, abs=1e-9)
    r, c = ARCH_RADIUS * span, ARCH_RADIUS * span - span / 2
    assert arch_rise(span, 0.0) == pytest.approx(np.sqrt(r * r - c * c))
    for d in np.linspace(0.1, 1.9, 10):
        assert arch_rise(span, d) == pytest.approx(arch_rise(span, -d))  # symmetric
        assert arch_rise(span, d) < arch_rise(span, d - 0.1)  # falls away from the apex


def test_grid_has_bays_and_columns_at_inner_crossings():
    assert len(GRID.bays()) == 2 * 3
    assert sorted(GRID.columns()) == [(1.0, 3.0), (1.0, 6.0)]


def test_each_vault_meets_the_four_arches_around_its_bay():
    for x0, x1, z0, z1 in GRID.bays():
        for t in np.linspace(0.05, 0.95, 7):
            x = x0 + t * (x1 - x0)
            z = z0 + t * (z1 - z0)
            rise_x = arch_rise(x1 - x0, x - (x0 + x1) / 2)
            rise_z = arch_rise(z1 - z0, z - (z0 + z1) / 2)
            assert GRID.height(x, z0) == pytest.approx(GRID.spring + rise_x, abs=1e-6)
            assert GRID.height(x0, z) == pytest.approx(GRID.spring + rise_z, abs=1e-6)


def test_crown_rises_the_lift_above_the_higher_arch():
    x0, x1, z0, z1 = GRID.bays()[0]
    higher = max(arch_rise(x1 - x0, 0.0), arch_rise(z1 - z0, 0.0))
    centre = GRID.height((x0 + x1) / 2, (z0 + z1) / 2)
    assert centre == pytest.approx(GRID.spring + higher + GRID.crown_lift)


def test_vault_mesh_faces_down_and_stays_between_springing_and_crown():
    mesh = build_vaults(GRID, n=8)
    heights = mesh.vertices[:, 2]  # plan coordinates: z is up
    assert heights.min() >= GRID.spring - 1e-9
    assert heights.max() <= GRID.crown() + 1e-9
    v = mesh.vertices[mesh.faces]
    normals = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    vault = np.array([p == "vault" for p in mesh.face_parts])
    assert vault.any() and (normals[vault][:, 2] < 0).all()  # seen from below
    assert set(mesh.face_parts) == {"vault", "soffit", "arch"}
    assert len(mesh.colors) == len(mesh.vertices)
