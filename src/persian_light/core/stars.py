"""The real night sky (pl-gdo.3): the stars of the Bright Star Catalogue, where they stand
over a place at a day and solar hour, and the colours they shine in.

**Source.** Hoffleit, D. & Warren, W. H. Jr. (1991), *The Bright Star Catalogue, 5th Revised
Ed. (Preliminary Version)*, Astronomical Data Center, NSSDC/ADC, catalogue V/50: every star
to about magnitude 6.5, the naked-eye sky. Fetched from the Harvard-Smithsonian copy,
http://tdc-www.harvard.edu/catalogs/bsc5.dat.gz (sha256 ``0471ced0...36cdb``), read by the
byte layout of its ReadMe (http://tdc-www.harvard.edu/catalogs/bsc5.readme). ``data/
bright_stars.csv`` is that file cut to the columns used here (``bsc5_to_csv``): the Harvard
Revised number, J2000 right ascension and declination (degrees), V magnitude, B-V colour, and
the catalogue's own galactic longitude and latitude. The 14 entries that are not stars (novae,
galaxies kept for their numbers) have no position and are left out.

**Clock.** The project's clock is a day of the year and a local solar hour, with no year or
longitude; the sun (``sunlight.sun_direction``) is a low-precision one. The stars are turned
by the same sun: local sidereal time is the sun's right ascension plus its hour angle, so a
star with the sun's right ascension stands exactly where the sun does. Positions are J2000;
precession since then (about a third of a degree) is far below what the clock resolves.

World axes as the core's plans are authored: metres, y up, north = +z, east = +x. The
renderers turn the sky in their own right-handed frame, z south (``core.frame``, pl-5xc).
"""

from __future__ import annotations

import csv
import math
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from importlib import resources
from pathlib import Path

import numpy as np

from persian_light.core.sunlight import SHIRAZ_LATITUDE

OBLIQUITY = 23.44  # degrees, as the sun's declination uses
BSC5_URL = "http://tdc-www.harvard.edu/catalogs/bsc5.dat.gz"
BSC5_SHA256 = "0471ced07fc241e625613baa689b2fa5f4b59fd733f731003e57d2d436036cdb"
CSV_FIELDS = ("hr", "ra", "dec", "vmag", "b_v", "glon", "glat")

# The galactic frame (IAU 1958, as restated for J2000 in the Hipparcos catalogue, ESA 1997,
# vol. 1, sec. 1.5.3): the north galactic pole's right ascension and declination, and the
# galactic longitude of the north celestial pole. Checked against every star's catalogued
# galactic coordinates in the tests.
GALACTIC_POLE_RA = 192.85948
GALACTIC_POLE_DEC = 27.12825
GALACTIC_LON_OF_NCP = 122.93192


@dataclass(frozen=True)
class Star:
    hr: int  # Harvard Revised number
    ra: float  # J2000, degrees
    dec: float  # J2000, degrees
    vmag: float
    b_v: float | None  # None where the catalogue has no colour
    glon: float  # the catalogue's galactic longitude and latitude, degrees
    glat: float


def bsc5_to_csv(dat: Path, out: Path) -> int:
    """Cut the catalogue's fixed-width file (``bsc5.dat``) to ``CSV_FIELDS``; returns the
    number of stars written. Byte columns from its ReadMe (1-based, inclusive)."""

    def field(line: str, a: int, b: int) -> str:
        return line[a - 1 : b].strip()

    rows = []
    for line in dat.read_text(encoding="latin-1").splitlines():
        line = line.ljust(197)
        if not field(line, 76, 77) or not field(line, 103, 107):
            continue  # removed from the catalogue: no position or magnitude
        ra = 15 * (
            int(field(line, 76, 77))
            + int(field(line, 78, 79)) / 60
            + float(field(line, 80, 83)) / 3600
        )
        dec = (
            int(field(line, 85, 86))
            + int(field(line, 87, 88)) / 60
            + int(field(line, 89, 90)) / 3600
        )
        if field(line, 84, 84) == "-":
            dec = -dec
        rows.append(
            (
                int(field(line, 1, 4)),
                f"{ra:.4f}",
                f"{dec:.4f}",
                field(line, 103, 107),
                field(line, 110, 114),
                field(line, 91, 96),
                field(line, 97, 102),
            )
        )
    with out.open("w", newline="") as f:
        f.write(
            f"# Bright Star Catalogue, 5th Revised Ed. (Hoffleit & Warren 1991), from {BSC5_URL}\n"
        )
        f.write(f"# sha256 {BSC5_SHA256}; cut by persian_light.core.stars.bsc5_to_csv\n")
        w = csv.writer(f)
        w.writerow(CSV_FIELDS)
        w.writerows(rows)
    return len(rows)


@cache
def bright_stars() -> tuple[Star, ...]:
    """Every star of the catalogue with a position and a magnitude (9,096)."""
    text = resources.files("persian_light.core").joinpath("data/bright_stars.csv").read_text()
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    out = []
    for r in csv.DictReader(lines):
        out.append(
            Star(
                int(r["hr"]),
                float(r["ra"]),
                float(r["dec"]),
                float(r["vmag"]),
                float(r["b_v"]) if r["b_v"] else None,
                float(r["glon"]),
                float(r["glat"]),
            )
        )
    return tuple(out)


def star(hr: int) -> Star:
    """A star by its Harvard Revised number."""
    for s in bright_stars():
        if s.hr == hr:
            return s
    raise KeyError(hr)


def equatorial(ra: float, dec: float) -> np.ndarray:
    """The unit vector toward right ascension ``ra``, declination ``dec`` (degrees): x toward
    RA 0 on the celestial equator, z toward the north celestial pole."""
    a, d = math.radians(ra), math.radians(dec)
    return np.array([math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)])


def sun_ecliptic_longitude(day_of_year: float) -> float:
    """The sun's ecliptic longitude (radians) that gives the project's declination,
    ``-23.44° cos(2π(d + 10)/365)`` = ``23.44° sin λ``."""
    return 2 * math.pi * (day_of_year + 10) / 365 - math.pi / 2


def sun_right_ascension(day_of_year: float) -> float:
    """The sun's right ascension, radians."""
    lam, eps = sun_ecliptic_longitude(day_of_year), math.radians(OBLIQUITY)
    return math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))


def sun_declination(day_of_year: float) -> float:
    """The project's declination of the sun (``sunlight.sun_direction``), radians."""
    return math.radians(-OBLIQUITY) * math.cos(2 * math.pi / 365 * (day_of_year + 10))


def sidereal_angle(day_of_year: float, solar_hour: float) -> float:
    """Local sidereal time as an angle (radians): the sun's right ascension plus its hour
    angle, ``15° (hour - 12)``."""
    return sun_right_ascension(day_of_year) + math.radians(15 * (solar_hour - 12))


def horizon_matrix(
    day_of_year: float, solar_hour: float, latitude: float = SHIRAZ_LATITUDE
) -> np.ndarray:
    """The 3x3 matrix taking an ``equatorial`` unit vector to the world direction it is seen
    in, over ``latitude`` at that day and hour (y up, north +z, east +x).

    Turn the sky by the sidereal angle about the pole, so a star's hour angle is measured from
    the meridian; then the meridian's point on the equator lies south at altitude 90° -
    latitude, the east point east, and the pole north at altitude ``latitude``. (Its
    determinant is -1: the sky is seen from inside.)"""
    phi, lst = math.radians(latitude), sidereal_angle(day_of_year, solar_hour)
    c, s = math.cos(-lst), math.sin(-lst)
    turn = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    meridian = [0.0, math.cos(phi), -math.sin(phi)]
    east = [1.0, 0.0, 0.0]
    pole = [0.0, math.sin(phi), math.cos(phi)]
    return np.column_stack([meridian, east, pole]) @ turn


def galactic_matrix() -> np.ndarray:
    """The 3x3 matrix taking an ``equatorial`` unit vector to galactic coordinates: x toward
    longitude 0 (the galactic centre), z toward the north galactic pole."""
    pole = equatorial(GALACTIC_POLE_RA, GALACTIC_POLE_DEC)
    ncp = np.array([0.0, 0.0, 1.0])
    # The north celestial pole lies at galactic longitude GALACTIC_LON_OF_NCP: so longitude
    # 0 is that far round from it, on the galactic equator.
    toward_ncp = ncp - (ncp @ pole) * pole
    toward_ncp /= np.linalg.norm(toward_ncp)
    side = np.cross(pole, toward_ncp)
    lon = math.radians(GALACTIC_LON_OF_NCP)
    x = math.cos(lon) * toward_ncp - math.sin(lon) * side
    y = np.cross(pole, x)
    return np.vstack([x, y, pole])


def colour_temperature(b_v: float) -> float:
    """A star's temperature (kelvin) from its B-V colour, by Ballesteros (2012), *New
    insights into black bodies*, EPL 97, 34008: ``4600 (1/(0.92 BV + 1.7) + 1/(0.92 BV +
    0.62))``."""
    return 4600 * (1 / (0.92 * b_v + 1.7) + 1 / (0.92 * b_v + 0.62))


def _cie_xyz(wavelength_nm: np.ndarray) -> np.ndarray:
    """The CIE 1931 2° colour-matching functions, by the multi-lobe fit of Wyman, Sloan &
    Shirley (2013), *Simple Analytic Approximations to the CIE XYZ Color Matching
    Functions*, JCGT 2(2)."""

    def g(x: np.ndarray, mu: float, s1: float, s2: float) -> np.ndarray:
        return np.exp(-0.5 * ((x - mu) / np.where(x < mu, s1, s2)) ** 2)

    x = wavelength_nm
    return np.stack(
        [
            1.056 * g(x, 599.8, 37.9, 31.0)
            + 0.362 * g(x, 442.0, 16.0, 26.7)
            - 0.065 * g(x, 501.1, 20.4, 26.2),
            0.821 * g(x, 568.8, 46.9, 40.5) + 0.286 * g(x, 530.9, 16.3, 31.1),
            1.217 * g(x, 437.0, 11.8, 36.0) + 0.681 * g(x, 459.0, 26.0, 13.8),
        ]
    )


XYZ_TO_LINEAR_SRGB = np.array(
    [[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]]
)


def star_colour(b_v: float | None) -> tuple[float, float, float]:
    """A star's colour, linear sRGB with its largest channel 1: a black body at the star's
    ``colour_temperature`` seen through the CIE observer. White where there's no colour."""
    if b_v is None:
        return (1.0, 1.0, 1.0)
    t = colour_temperature(b_v)
    nm = np.arange(380.0, 781.0, 5.0)
    m = nm * 1e-9
    planck = m**-5 / np.expm1(1.4388e-2 / (m * t))
    rgb = XYZ_TO_LINEAR_SRGB @ (_cie_xyz(nm) @ planck)
    rgb = np.clip(rgb, 0, None)
    rgb /= rgb.max()
    return (float(rgb[0]), float(rgb[1]), float(rgb[2]))


def star_table(stars: Iterable[Star] = ()) -> np.ndarray:
    """The renderers' table, float32, a row per star: the equatorial unit vector (x, y, z),
    V magnitude, and colour (r, g, b)."""
    rows = [
        (*equatorial(s.ra, s.dec), s.vmag, *star_colour(s.b_v))
        for s in (tuple(stars) or bright_stars())
    ]
    return np.asarray(rows, np.float32)
