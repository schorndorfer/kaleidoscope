"""The cloud field over the open courts (pl-2rl.1), the same in every renderer."""

import math

import numpy as np
import pytest

from persian_light.core.weather import (
    CLOUD_HEIGHT,
    SCALES,
    SPEEDS,
    WIND,
    cloud_density,
    cloud_noise,
    cover_thresholds,
    drift_offsets,
    drift_seconds,
    layer_point,
    sun_through_clouds,
    threshold_for,
)


@pytest.fixture(scope="module")
def tex():
    return cloud_noise()


@pytest.fixture(scope="module")
def thresholds(tex):
    return cover_thresholds(tex)


def test_the_noise_keeps_16_bits_in_its_image(tex):
    from persian_light.core.weather import cloud_image, from_image

    back = from_image(np.asarray(cloud_image(tex)))
    assert np.abs(back - tex).max() <= 0.5 / 65535 + 1e-12


def test_the_noise_tiles_seamlessly(tex):
    """Across the wrap, neighbouring texels differ no more than inside the texture."""
    inside = np.abs(np.diff(tex[:, 200:202], axis=1)).mean()
    for a, b in ((tex[:, -1], tex[:, 0]), (tex[-1, :], tex[0, :])):
        assert np.abs(a - b).mean() < 1.5 * inside
    assert tex.min() == 0.0 and tex.max() == 1.0


@pytest.mark.parametrize("cover", [0.0, 0.15, 0.3, 0.6, 0.9, 1.0])
def test_cover_is_the_share_of_sky_in_cloud(tex, thresholds, cover):
    """Measured somewhere and somewhen other than the calibration."""
    rng = np.random.default_rng(2)
    x, z = rng.uniform(-80_000, 80_000, 100_000), rng.uniform(-80_000, 80_000, 100_000)
    offsets = drift_offsets(drift_seconds(355, 16.25, 12.5))
    d = cloud_density(tex, x, z, offsets, threshold_for(cover, thresholds))
    assert abs((d > 0.5).mean() - cover) < 0.02


def test_the_clouds_drift_with_the_wind(tex, thresholds):
    """A second later, the field has moved by the wind: the density at p + wind·dt, read
    with the later drift, is the density at p before (the broad scale alone, to be exact)."""
    t = drift_seconds(172, 9.0)
    (u0, v0), _ = drift_offsets(t)
    (u1, v1), _ = drift_offsets(t + 10.0)
    du, dv = (u1 - u0) % 1.0, (v1 - v0) % 1.0
    expect_u = (WIND[0] * SPEEDS[0] * 10.0 / SCALES[0]) % 1.0
    expect_v = (WIND[1] * SPEEDS[0] * 10.0 / SCALES[0]) % 1.0
    assert math.isclose(du, expect_u, abs_tol=1e-9) and math.isclose(dv, expect_v, abs_tol=1e-9)
    for o in drift_offsets(t):
        assert all(0.0 <= c < 1.0 for c in o)


def test_a_moment_always_has_the_same_clouds(tex, thresholds):
    x, z = np.linspace(-3000, 3000, 50), np.linspace(-2000, 4000, 50)
    th = threshold_for(0.4, thresholds)
    a = cloud_density(tex, x, z, drift_offsets(drift_seconds(80, 10.0, 3.0)), th)
    b = cloud_density(tex, x, z, drift_offsets(drift_seconds(80, 10.0, 3.0)), th)
    assert np.array_equal(a, b)


def test_the_sun_s_ray_meets_the_layer():
    """From the court toward a sun 30° up in the south, the ray crosses the layer
    height / tan(30°) to the south."""
    sun = np.array([0.0, math.sin(math.radians(30)), -math.cos(math.radians(30))])
    x, z = layer_point(np.array([5.0, 1.0, 2.0]), sun)
    assert math.isclose(x, 5.0, abs_tol=1e-9)
    assert math.isclose(z, 2.0 - (CLOUD_HEIGHT - 1.0) / math.tan(math.radians(30)), rel_tol=1e-9)
    assert layer_point(np.zeros(3), np.array([1.0, 0.0, 0.0])) is None
    assert sun_through_clouds(np.array(1.0)) == pytest.approx(0.25)
    assert sun_through_clouds(np.array(0.0)) == 1.0
