"""The real night sky (pl-gdo.3): the Bright Star Catalogue, turned by the project's sun."""

import math

import numpy as np
import pytest

from persian_light.core.stars import (
    bright_stars,
    equatorial,
    galactic_matrix,
    horizon_matrix,
    star,
    star_colour,
    star_table,
    sun_declination,
    sun_right_ascension,
)
from persian_light.core.sunlight import sun_direction
from persian_light.persia.world import SHIRAZ

POLARIS, VEGA, BETELGEUSE, SIRIUS, RIGEL = 424, 7001, 2061, 2491, 1713


def altitude_azimuth(hr: int, day: float, hour: float) -> tuple[float, float]:
    s = star(hr)
    v = horizon_matrix(day, hour, SHIRAZ.latitude) @ equatorial(s.ra, s.dec)
    return math.degrees(math.asin(v[1])), math.degrees(math.atan2(v[0], v[2])) % 360


def test_the_catalogue_is_the_naked_eye_sky():
    stars = bright_stars()
    assert len(stars) == 9096  # 9,110 entries less the 14 that are not stars
    assert min(s.vmag for s in stars) == -1.46  # Sirius
    assert star(SIRIUS).vmag == -1.46 and abs(star(SIRIUS).dec + 16.716) < 0.01


@pytest.mark.parametrize(("day", "hour"), [(80, 9.0), (172, 15.5), (355, 7.3), (300, 12.0)])
def test_the_stars_turn_with_the_sun(day, hour):
    """A star where the sun is in the sky stands where the sun does, at any hour."""
    sun = equatorial(math.degrees(sun_right_ascension(day)), math.degrees(sun_declination(day)))
    assert np.allclose(
        horizon_matrix(day, hour, SHIRAZ.latitude) @ sun,
        sun_direction(hour, day, SHIRAZ.latitude),
        atol=1e-9,
    )


def test_polaris_stands_north_at_the_latitude():
    for day, hour in [(1, 0.0), (172, 22.0), (355, 4.0)]:
        alt, az = altitude_azimuth(POLARIS, day, hour)
        assert abs(alt - SHIRAZ.latitude) < 1.0  # Polaris is 0.74° from the pole
        assert min(az, 360 - az) < 2.0


def test_the_seasons_skies():
    """Vega overhead on a midsummer night; Orion and Sirius rising in the south-east on a
    December evening and setting in the south-west before dawn; neither up in June."""
    assert altitude_azimuth(VEGA, 172, 1.0)[0] > 75
    alt, az = altitude_azimuth(BETELGEUSE, 355, 22.0)
    assert alt > 40 and 90 < az < 180
    alt, az = altitude_azimuth(SIRIUS, 355, 4.0)
    assert alt > 10 and 180 < az < 270
    assert altitude_azimuth(BETELGEUSE, 172, 22.0)[0] < 0
    assert altitude_azimuth(SIRIUS, 172, 22.0)[0] < 0


def test_the_galactic_frame_matches_the_catalogue():
    """The IAU galactic pole, from the Hipparcos catalogue's constants, puts every star at
    the galactic longitude and latitude the Bright Star Catalogue gives it."""
    g = galactic_matrix()
    assert np.allclose(g @ g.T, np.eye(3), atol=1e-12)
    errors = []
    for s in bright_stars():
        x, y, z = g @ equatorial(s.ra, s.dec)
        lon, lat = math.degrees(math.atan2(y, x)) % 360, math.degrees(math.asin(z))
        d_lon = ((lon - s.glon + 180) % 360 - 180) * math.cos(math.radians(lat))
        errors.append(math.hypot(d_lon, lat - s.glat))
    assert np.median(errors) < 0.01 and max(errors) < 0.2  # catalogue rounding is 0.01°


def test_star_colours_follow_temperature():
    """Rigel blue-white, the sun's colour (B-V 0.65) near white, Betelgeuse orange."""
    rigel, sunlike, betelgeuse = (
        star_colour(b) for b in (star(RIGEL).b_v, 0.65, star(BETELGEUSE).b_v)
    )
    assert rigel[2] == 1.0 and rigel[0] < 0.7
    assert min(sunlike) > 0.8 and sunlike[0] == 1.0
    assert betelgeuse[0] == 1.0 and betelgeuse[2] < 0.4
    assert star_colour(None) == (1.0, 1.0, 1.0)


def test_the_renderers_table():
    t = star_table()
    assert t.shape == (9096, 7) and t.dtype == np.float32
    assert np.allclose(np.linalg.norm(t[:, :3], axis=1), 1.0, atol=1e-6)
    assert np.all(t[:, 4:].max(axis=1) > 0.999)
