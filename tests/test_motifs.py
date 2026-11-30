"""The carpets' curvilinear motifs (persia/motifs.py, pl-73x.1)."""

import numpy as np
import pytest
from shapely.affinity import scale

from persian_light.persia import motifs as m


def _union(shapes):
    return m.outline(shapes)


def _mirror_error(shapes):
    """How far a motif is from its own mirror image across x = 0, as a share of its area."""
    whole = _union(shapes)
    flipped = scale(whole, xfact=-1, yfact=1, origin=(0, 0))
    return whole.symmetric_difference(flipped).area / whole.area


@pytest.mark.parametrize(
    "shapes",
    [
        m.palmette((0, 0), 0.3),
        m.rosette((0, 0), 0.1),
        m.split_leaf((0, 0), 0.25),
        m.vine(m.spiral((0, 0), 0.02, 0.2, 3.6, -0.85, 80), 0.012, 0.07, 0.05),
        [m.leaf((0, 0), (0.1, 0.2), 0.04)],
    ],
)
def test_every_shape_is_a_clean_filled_region(shapes):
    assert shapes
    for s in shapes:
        assert s.polygon.is_valid and not s.polygon.is_empty and s.polygon.area > 0
        assert s.role


def test_palmette_and_split_leaf_are_mirror_symmetric():
    assert _mirror_error(m.palmette((0, 0), 0.3)) < 0.01
    assert _mirror_error(m.split_leaf((0, 0), 0.25)) < 0.01


def test_rosette_has_its_petals_and_a_heart():
    shapes = m.rosette((0, 0), 0.1, petals=8)
    roles = [s.role for s in shapes]
    assert roles.count("petal") == 8 and roles.count("heart") == 1


def test_a_vine_buds_leaves_along_its_length_alternating_sides():
    path = np.column_stack([np.linspace(0, 1, 100), np.zeros(100)])
    shapes = m.vine(path, 0.01, leaf_every=0.1, leaf_size=0.05)
    leaves = [s for s in shapes if s.role == "leaf"]
    assert 8 <= len(leaves) <= 10
    sides = [np.sign(s.polygon.centroid.y) for s in leaves]
    assert all(a == -b for a, b in zip(sides, sides[1:], strict=False))


def test_motifs_scale_and_turn_with_their_arguments():
    small, big = _union(m.palmette((0, 0), 0.1)), _union(m.palmette((0, 0), 0.2))
    assert big.area == pytest.approx(small.area * 4, rel=0.02)
    up = _union(m.palmette((0, 0), 0.2))
    turned = _union(m.palmette((0, 0), 0.2, turn=np.pi))
    assert up.centroid.y > 0 > turned.centroid.y


def test_the_same_arguments_give_the_same_shapes():
    a, b = m.palmette((1, 2), 0.3, turn=0.4), m.palmette((1, 2), 0.3, turn=0.4)
    assert all(x.polygon.equals(y.polygon) and x.role == y.role for x, y in zip(a, b, strict=True))


def test_herati_field_fills_the_carpet_field_and_stays_mirror_symmetric():
    """The herati lattice is centred on the carpet, so the carpet stays mirror-symmetric both
    ways, and the field is no longer one flat colour."""
    from persian_light.persia.carpets import CarpetDesign, render_carpet

    a = np.asarray(render_carpet(CarpetDesign("kashan", 2.0, 3.0, abrash=0))).astype(float)
    assert np.abs(a - a[:, ::-1]).mean() < 2 and np.abs(a - a[::-1]).mean() < 2
    field = a[90:200, 200:310]  # inside the field, between the corner and the medallion
    assert len(np.unique(field.reshape(-1, 3), axis=0)) > 50


def test_the_first_versions_star_field_is_still_available():
    from persian_light.persia.carpets import CarpetDesign, render_carpet

    stars = np.asarray(render_carpet(CarpetDesign("kashan", 2.0, 3.0, field="stars")))
    herati = np.asarray(render_carpet(CarpetDesign("kashan", 2.0, 3.0)))
    assert stars.shape == herati.shape and np.abs(stars.astype(int) - herati).mean() > 5


def test_floral_medallion_is_symmetric_and_the_star_one_remains():
    from persian_light.persia.carpets import CarpetDesign, render_carpet

    floral = np.asarray(render_carpet(CarpetDesign("isfahan", 2.0, 3.0, abrash=0))).astype(float)
    assert np.abs(floral - floral[:, ::-1]).mean() < 2 and np.abs(floral - floral[::-1]).mean() < 2
    centre = floral[300:470, 180:330]  # the medallion: many colours, not a flat star on a ground
    assert len(np.unique(centre.reshape(-1, 3), axis=0)) > 100
    star = np.asarray(render_carpet(CarpetDesign("isfahan", 2.0, 3.0, abrash=0, medallion="star")))
    assert np.abs(star.astype(float) - floral).mean() > 5


def test_floral_border_is_symmetric_rich_and_the_star_one_remains():
    from persian_light.persia.carpets import CarpetDesign, render_carpet

    floral = np.asarray(render_carpet(CarpetDesign("tabriz", 2.0, 3.0, abrash=0))).astype(float)
    assert np.abs(floral - floral[:, ::-1]).mean() < 2 and np.abs(floral - floral[::-1]).mean() < 2
    side = floral[150:600, 12:80]  # the left border, away from the corners
    assert len(np.unique(side.reshape(-1, 3), axis=0)) > 100
    stars = np.asarray(render_carpet(CarpetDesign("tabriz", 2.0, 3.0, abrash=0, border="stars")))
    assert np.abs(stars[150:600, 12:80].astype(float) - side).mean() > 10
