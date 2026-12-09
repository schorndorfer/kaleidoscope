"""The moon over Shiraz (pl-2rl.3): where it stands and how much of it is lit, for a year, a
day of the year and a local solar hour.

**Source.** Paul Schlyter, *How to compute planetary positions*,
https://stjarnhimlen.se/comp/ppcomp.html: the moon's and sun's mean orbital elements (sec.
4), Kepler's equation (sec. 6), the moon's position (sec. 7) with its perturbations in
longitude, latitude and distance (sec. 9: the evection, the variation, the yearly equation
and the rest, every term the page gives), the conversion to equatorial coordinates (sec.
12), the moon's parallax (sec. 13) and its phase (sec. 15). The page puts the moon within
1-2 arcminutes in the 20th and 21st centuries, the error growing to about 7 arcminutes a
millennium away. The tests check it against Fred Espenak's table of the moon's phases
(NASA GSFC, https://eclipse.gsfc.nasa.gov/phase/phases1801.html, from Meeus'
*Astronomical Algorithms*) for 1876 and 1888.

**The year.** The project's clock has a day of the year and a solar hour but no year; the
moon needs one. 1876, when the Nasir al-Mulk mosque was begun, is the default (the owner's
choice, 9 Dec 2026): a year of the major lunar standstill, when December's full moons rode
almost to the zenith over Shiraz.

**The clock.** The solar hour is local mean solar time at Shiraz, so Universal Time is the
hour less the longitude's 3.5 hours. The moon's right ascension and declination are then
placed in the sky by the same sidereal turning as the stars (``stars.horizon_matrix``,
from the project's own sun), so the moon stands in its right place among them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

import numpy as np

from persian_light.core.stars import equatorial, horizon_matrix
from persian_light.core.sunlight import SHIRAZ_LATITUDE

# The moon's face: NASA SVS's CGI Moon Kit (Ernie Wright, Noah Petro; svs.gsfc.nasa.gov/4720),
# its LROC colour map lroc_color_poles_1k.jpg (sha256 below), reduced to grey at 512 x 256.
# Equirectangular, lunar longitude 0 (the face toward Earth) at the middle, north at the top.
ALBEDO_PATH = Path(__file__).parent / "data" / "moon_albedo.png"
ALBEDO_SOURCE = "http://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/lroc_color_poles_1k.jpg"
ALBEDO_SOURCE_SHA256 = "b246064f217f8d479df78c49c7c8595a8f5fbda008a72fd539978d2e121e0109"

DEFAULT_YEAR = 1876  # the mosque begun; a major lunar standstill
SHIRAZ_LONGITUDE = 52.5425  # degrees east (Wikipedia: 29°36′36″N 52°32′33″E)
MOON_DIAMETER_ARCSEC = 1873.7 * 60  # arcseconds at one Earth radius: d = 1873.7" * 60 / r (sec. 15)


def day_number(year: int, day_of_year: float, ut_hours: float) -> float:
    """Schlyter's day number d: days since 2000 Jan 0.0 UT (1999 Dec 31, 0:00 UT)."""
    whole = (date(year, 1, 1) - date(1999, 12, 31)).days
    return whole + (day_of_year - 1) + ut_hours / 24.0


def calendar_day(year: int, day_of_year: float) -> float:
    """The year's own day number for the project's day of the year. The project counts a
    365-day year (its captions put day 60 on 1 March), so in a leap year every day from
    March on is one later in the year's own count; 29 February is never reached."""
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    return day_of_year + 1.0 if leap and day_of_year >= 60.0 else day_of_year


def universal_time(solar_hour: float, longitude: float = SHIRAZ_LONGITUDE) -> float:
    """Universal Time (hours, may run past 0..24) for a local mean solar hour."""
    return solar_hour - longitude / 15.0


def _rev(x: float) -> float:
    return x % 360.0


def _sind(x: float) -> float:
    return math.sin(math.radians(x))


def _cosd(x: float) -> float:
    return math.cos(math.radians(x))


def _kepler(m: float, e: float) -> float:
    """The eccentric anomaly (degrees) for mean anomaly ``m``, iterated to 1e-7°."""
    ecc = m + math.degrees(e) * _sind(m) * (1.0 + e * _cosd(m))
    for _ in range(20):
        step = (ecc - math.degrees(e) * _sind(ecc) - m) / (1 - e * _cosd(ecc))
        ecc -= step
        if abs(step) < 1e-7:
            break
    return ecc


@dataclass(frozen=True)
class Moon:
    lon: float  # geocentric ecliptic longitude, degrees
    lat: float  # geocentric ecliptic latitude, degrees
    distance: float  # Earth radii
    ra: float  # geocentric right ascension, degrees
    dec: float  # geocentric declination, degrees
    sun_lon: float  # the sun's ecliptic longitude, degrees
    elongation: float  # from the sun, degrees: 0 new, 180 full
    phase_angle: float  # sun-moon-earth, degrees (Schlyter's FV)
    illuminated: float  # the lit share of the disc, 0..1

    @property
    def parallax(self) -> float:
        """Horizontal parallax, degrees."""
        return math.degrees(math.asin(1.0 / self.distance))

    @property
    def angular_radius(self) -> float:
        """Apparent radius, degrees."""
        return MOON_DIAMETER_ARCSEC / self.distance / 3600.0 / 2.0

    @property
    def waxing(self) -> bool:
        """Lit on the west (evening) side, growing toward full."""
        return (self.lon - self.sun_lon) % 360.0 < 180.0


def moon_at(d: float) -> Moon:
    """The moon at Schlyter day number ``d``."""
    # The sun (sec. 4, 5).
    ws = 282.9404 + 4.70935e-5 * d
    es = 0.016709 - 1.151e-9 * d
    ms = _rev(356.0470 + 0.9856002585 * d)
    ecl = 23.4393 - 3.563e-7 * d
    es_anom = _kepler(ms, es)
    xv, yv = _cosd(es_anom) - es, math.sqrt(1 - es * es) * _sind(es_anom)
    sun_lon = _rev(math.degrees(math.atan2(yv, xv)) + ws)

    # The moon's elements (sec. 4) and its place on the ellipse (sec. 6, 7).
    n = _rev(125.1228 - 0.0529538083 * d)
    i = 5.1454
    w = _rev(318.0634 + 0.1643573223 * d)
    a = 60.2666
    e = 0.054900
    m = _rev(115.3654 + 13.0649929509 * d)
    ecc = _kepler(m, e)
    xv, yv = a * (_cosd(ecc) - e), a * (math.sqrt(1 - e * e) * _sind(ecc))
    v = math.degrees(math.atan2(yv, xv))
    r = math.hypot(xv, yv)
    xh = r * (_cosd(n) * _cosd(v + w) - _sind(n) * _sind(v + w) * _cosd(i))
    yh = r * (_sind(n) * _cosd(v + w) + _cosd(n) * _sind(v + w) * _cosd(i))
    zh = r * (_sind(v + w) * _sind(i))
    lon = math.degrees(math.atan2(yh, xh))
    lat = math.degrees(math.atan2(zh, math.hypot(xh, yh)))

    # The perturbations (sec. 9).
    ls = ms + ws
    lm = m + w + n
    dd = lm - ls
    f = lm - n
    lon += (
        -1.274 * _sind(m - 2 * dd)
        + 0.658 * _sind(2 * dd)
        - 0.186 * _sind(ms)
        - 0.059 * _sind(2 * m - 2 * dd)
        - 0.057 * _sind(m - 2 * dd + ms)
        + 0.053 * _sind(m + 2 * dd)
        + 0.046 * _sind(2 * dd - ms)
        + 0.041 * _sind(m - ms)
        - 0.035 * _sind(dd)
        - 0.031 * _sind(m + ms)
        - 0.015 * _sind(2 * f - 2 * dd)
        + 0.011 * _sind(m - 4 * dd)
    )
    lat += (
        -0.173 * _sind(f - 2 * dd)
        - 0.055 * _sind(m - f - 2 * dd)
        - 0.046 * _sind(m + f - 2 * dd)
        + 0.033 * _sind(f + 2 * dd)
        + 0.017 * _sind(2 * m + f)
    )
    r += -0.58 * _cosd(m - 2 * dd) - 0.46 * _cosd(2 * dd)
    lon = _rev(lon)

    # Equatorial (sec. 12).
    xg = r * _cosd(lon) * _cosd(lat)
    yg = r * _sind(lon) * _cosd(lat)
    zg = r * _sind(lat)
    xe = xg
    ye = yg * _cosd(ecl) - zg * _sind(ecl)
    ze = yg * _sind(ecl) + zg * _cosd(ecl)
    ra = _rev(math.degrees(math.atan2(ye, xe)))
    dec = math.degrees(math.atan2(ze, math.hypot(xe, ye)))

    # The phase (sec. 15).
    elong = math.degrees(math.acos(max(-1.0, min(1.0, _cosd(sun_lon - lon) * _cosd(lat)))))
    fv = 180.0 - elong
    return Moon(lon, lat, r, ra, dec, sun_lon, elong, fv, (1 + _cosd(fv)) / 2)


def moon(day_of_year: float, solar_hour: float, year: int = DEFAULT_YEAR) -> Moon:
    """The moon at a day of the year and a local solar hour at Shiraz."""
    return moon_at(day_number(year, calendar_day(year, day_of_year), universal_time(solar_hour)))


def moon_direction(
    day_of_year: float,
    solar_hour: float,
    year: int = DEFAULT_YEAR,
    latitude: float = SHIRAZ_LATITUDE,
) -> np.ndarray:
    """Unit vector toward the moon as seen from Shiraz (y up, north +z, east +x, the plan as
    authored; the renderers negate z, ``core.frame``): turned by
    the stars' sidereal clock, then lowered by its parallax (sec. 13: alt_topoc = alt_geoc
    - mpar cos(alt_geoc), up to a degree near the horizon)."""
    mo = moon(day_of_year, solar_hour, year)
    v = horizon_matrix(day_of_year, solar_hour, latitude) @ equatorial(mo.ra, mo.dec)
    alt = math.asin(max(-1.0, min(1.0, v[1])))
    alt -= math.radians(mo.parallax) * math.cos(alt)
    horiz = math.hypot(v[0], v[2])
    ax, az = (v[0] / horiz, v[2] / horiz) if horiz > 1e-12 else (0.0, 1.0)
    return np.array([math.cos(alt) * ax, math.sin(alt), math.cos(alt) * az])


def moonlight(m: Moon) -> float:
    """The moon's light against a full moon's (1 at full, at the mean distance), from
    Schlyter's magnitude, ``0.026 FV + 4e-9 FV^4`` plus the distance term: the phase law
    drops faster than the lit area (a quarter moon gives about a tenth of full)."""
    fv = m.phase_angle
    mag = 5 * math.log10(m.distance / 60.2666) + 0.026 * fv + 4.0e-9 * fv**4
    return 10 ** (-0.4 * mag)


@cache
def albedo_mean() -> float:
    """The face's mean grey (0..1) over the near side, as it is seen: the shader divides by
    it, so the full moon's brightness is the light's and the map gives only its markings."""
    from PIL import Image

    grey = np.asarray(Image.open(ALBEDO_PATH), dtype=np.float64) / 255.0
    h, w = grey.shape
    lon = (np.arange(w) + 0.5) / w * 360.0 - 180.0
    lat = 90.0 - (np.arange(h) + 0.5) / h * 180.0
    # Seen face on, each point counts by its foreshortened area: cos(lat)^2 cos(lon).
    weight = np.outer(np.cos(np.radians(lat)) ** 2, np.clip(np.cos(np.radians(lon)), 0, None))
    return float((grey * weight).sum() / weight.sum())
