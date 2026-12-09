"""The web viewer's sun and moon stand where the core puts them, from anywhere (pl-8xw.4).

The viewer ports core/sunlight.py and core/moon.py by hand. Reference frames don't notice a
moon a degree out, so the numbers are compared."""

import json
import re
import subprocess
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

from persian_light.core.moon import moon_direction
from persian_light.core.sunlight import sun_direction
from persian_light.core.world import Place
from persian_light.persia.world import SHIRAZ

ROOT = Path(__file__).parent.parent
PLACES = [SHIRAZ, Place("Dunedin", -45.9, 170.5), Place("Tromso", 69.6, 19.0)]
MOMENTS = [
    {"year": year, "day": day, "hour": hour, "place": asdict(place)}
    for place in PLACES
    for year, day, hour in [(1876, 172, 9.0), (1876, 363, 22.8), (1900, 80, 15.5), (2026, 300, 3.0)]
]


@pytest.fixture(scope="module")
def web():
    if not (ROOT / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    command = ["node", str(ROOT / "tools" / "web_sky.mjs"), json.dumps(MOMENTS)]
    run = subprocess.run(command, capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def to_engine(v):
    """The renderers' z points south (core/frame.py)."""
    return np.array([v[0], v[1], -v[2]])


def test_the_sun_agrees(web):
    for m, seen in zip(MOMENTS, web, strict=True):
        expected = to_engine(sun_direction(m["hour"], m["day"], m["place"]["latitude"]))
        assert np.allclose(seen["sun"], expected, atol=1e-6), m


def test_the_moon_agrees(web):
    for m, seen in zip(MOMENTS, web, strict=True):
        place = Place(**m["place"])
        expected = to_engine(moon_direction(m["day"], m["hour"], m["year"], place))
        assert np.allclose(seen["moon"], expected, atol=1e-6), m


def test_the_viewer_names_no_world():
    """Comments may say what a thing was made for; code may not depend on it."""
    for path in (ROOT / "web" / "src").glob("*.ts"):
        code = re.sub(r"/\*.*?\*/|(?<!:)//[^\n]*", "", path.read_text(), flags=re.S)
        found = re.findall(r"shiraz_?l\w+|overshiraz|persia/|['\"]persia['\"]", code, flags=re.I)
        assert not found, f"{path.name}: {found}"
