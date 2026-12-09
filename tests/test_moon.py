"""The moon over Shiraz (pl-2rl.3), from Schlyter's method, checked against NASA's tables."""

import math
from datetime import datetime

import numpy as np
import pytest

from persian_light.core.moon import (
    calendar_day,
    day_number,
    moon,
    moon_at,
    moon_direction,
    moonlight,
    universal_time,
)
from persian_light.core.stars import horizon_matrix
from persian_light.persia.world import SHIRAZ

# Fred Espenak, Phases of the Moon: 1801 to 1900 (NASA GSFC, from Meeus), UT: 1876 and 1888.
ESPENAK = {
    1876: (
        "Jan 4 15:24 Q1|Jan 11 06:23 F|Jan 18 08:50 Q3|Jan 26 13:42 N|Feb 3 01:53 Q1|"
        "Feb 9 17:47 F|Feb 17 04:56 Q3|Feb 25 06:21 N|Mar 3 09:48 Q1|Mar 10 06:12 F|"
        "Mar 18 01:25 Q3|Mar 25 20:12 N|Apr 1 16:12 Q1|Apr 8 19:39 F|Apr 16 20:38 Q3|"
        "Apr 24 07:04 N|Apr 30 22:27 Q1|May 8 09:53 F|May 16 13:27 Q3|May 23 15:25 N|"
        "May 30 05:49 Q1|Jun 7 00:38 F|Jun 15 03:15 Q3|Jun 21 22:17 N|Jun 28 15:14 Q1|"
        "Jul 6 15:38 F|Jul 14 13:56 Q3|Jul 21 04:53 N|Jul 28 03:19 Q1|Aug 5 06:38 F|"
        "Aug 12 21:59 Q3|Aug 19 12:26 N|Aug 26 18:18 Q1|Sep 3 21:14 F|Sep 11 04:21 Q3|"
        "Sep 17 21:55 N|Sep 25 12:04 Q1|Oct 3 10:56 F|Oct 10 10:20 Q3|Oct 17 09:57 N|"
        "Oct 25 07:55 Q1|Nov 1 23:31 F|Nov 8 17:17 Q3|Nov 16 00:48 N|Nov 24 04:27 Q1|"
        "Dec 1 11:04 F|Dec 8 02:24 Q3|Dec 15 18:14 N|Dec 23 23:42 Q1|Dec 30 21:59 F"
    ),
    1888: (
        "Jan 6 11:42 Q3|Jan 13 08:39 N|Jan 21 04:49 Q1|Jan 28 23:19 F|Feb 4 19:26 Q3|"
        "Feb 11 23:53 N|Feb 20 01:59 Q1|Feb 27 11:58 F|Mar 5 03:26 Q3|Mar 12 16:21 N|"
        "Mar 20 20:43 Q1|Mar 27 22:08 F|Apr 3 12:41 Q3|Apr 11 09:08 N|Apr 19 11:52 Q1|"
        "Apr 26 06:22 F|May 2 23:47 Q3|May 11 01:24 N|May 18 23:05 Q1|May 25 13:40 F|"
        "Jun 1 12:53 Q3|Jun 9 16:34 N|Jun 17 06:50 Q1|Jun 23 21:08 F|Jul 1 03:53 Q3|"
        "Jul 9 06:17 N|Jul 16 12:13 Q1|Jul 23 05:45 F|Jul 30 20:30 Q3|Aug 7 18:21 N|"
        "Aug 14 16:44 Q1|Aug 21 16:20 F|Aug 29 14:18 Q3|Sep 6 04:56 N|Sep 12 22:00 Q1|"
        "Sep 20 05:24 F|Sep 28 08:30 Q3|Oct 5 14:34 N|Oct 12 05:29 Q1|Oct 19 21:09 F|"
        "Oct 28 01:56 Q3|Nov 4 00:02 N|Nov 10 16:16 Q1|Nov 18 15:16 F|Nov 26 17:21 Q3|"
        "Dec 3 10:06 N|Dec 10 06:46 Q1|Dec 18 10:41 F|Dec 26 06:00 Q3"
    ),
}
ELONGATION = {"N": 0.0, "Q1": 90.0, "F": 180.0, "Q3": 270.0}


@pytest.mark.parametrize("year", sorted(ESPENAK))
def test_the_phases_fall_when_nasa_s_tables_say(year):
    """At each tabled new, quarter and full moon, the moon stands that far east of the sun
    in longitude, within 0.15° (about 17 minutes of its motion)."""
    for row in ESPENAK[year].split("|"):
        mon, dd, hm, kind = row.split()
        t = datetime.strptime(f"{year} {mon} {dd} {hm}", "%Y %b %d %H:%M")
        m = moon_at(day_number(year, t.timetuple().tm_yday, t.hour + t.minute / 60))
        off = (m.lon - m.sun_lon - ELONGATION[kind] + 180) % 360 - 180
        assert abs(off) < 0.15, (row, off)


def _at(text: str):
    t = datetime.strptime(text, "%Y %b %d %H:%M")
    return moon_at(day_number(t.year, t.timetuple().tm_yday, t.hour + t.minute / 60))


def test_full_and_new():
    full = _at("1876 Dec 1 11:04")  # 1876 is a leap year: day 336
    new = _at("1876 Dec 15 18:14")
    assert full.illuminated > 0.99 and new.illuminated < 0.01
    assert moonlight(full) == pytest.approx(1.0, abs=0.15)
    quarter = _at("1876 Dec 23 23:42")  # first quarter
    assert 0.45 < quarter.illuminated < 0.55 and quarter.waxing
    assert 0.05 < moonlight(quarter) < 0.15  # a quarter moon gives about a tenth of full


def test_1876_was_a_major_standstill():
    """The moon rode to +28.7° of declination in 1876, the major standstill, against 22° in
    1888; the full moon of 29-30 December 1876 passed within 1.5° of the zenith."""

    def top(year):
        return max(
            moon_at(day_number(year, d, h)).dec for d in range(1, 366) for h in (0, 6, 12, 18)
        )

    assert top(1876) > 28.5 and top(1888) < 23.0
    # 29 December is the project's day 363 (a 365-day count), 1876's own day 364.
    assert calendar_day(1876, 363) == 364 and calendar_day(1876, 59) == 59
    assert calendar_day(1877, 363) == 363
    best = max(
        math.degrees(math.asin(moon_direction(363, h / 10, 1876, SHIRAZ)[1]))
        for h in range(200, 240)
    )
    assert best > 88.4
    assert moon(363, 22.8, 1876, SHIRAZ.longitude).illuminated > 0.97


def test_the_moon_s_size():
    """About half a degree across (Schlyter's d = 1873.7" * 60 / r): 29.4' at apogee's 63.8
    Earth radii, 33.5' at perigee's 56 Earth radii."""
    sizes = [2 * moon_at(d).angular_radius * 60 for d in range(-45000, -44600)]
    assert 29.0 < min(sizes) < 30.5 and 32.8 < max(sizes) < 33.8


def test_the_clock():
    assert universal_time(12.0, 52.5425) == pytest.approx(12.0 - 52.5425 / 15)
    assert day_number(2000, 1, 0.0) == 1.0  # 2000 Jan 1, 0h = day 1 (Jan 0.0 is day 0)


def test_the_moon_stands_among_the_stars():
    """Before parallax, the moon's direction is its right ascension and declination turned
    by the stars' own clock; parallax only lowers it, by under a degree and a quarter."""
    from persian_light.core.stars import equatorial

    for day, hour in ((80, 21.0), (172, 2.5), (355, 23.0)):
        mo = moon(day, hour, 1876, SHIRAZ.longitude)
        geo = horizon_matrix(day, hour, SHIRAZ.latitude) @ equatorial(mo.ra, mo.dec)
        topo = moon_direction(day, hour, 1876, SHIRAZ)
        drop = math.degrees(math.asin(geo[1]) - math.asin(topo[1]))
        assert 0.0 <= drop < 1.25
        assert np.allclose(np.linalg.norm(topo), 1.0)
        # the same bearing
        assert abs(math.atan2(geo[0], geo[2]) - math.atan2(topo[0], topo[2])) < 1e-9
