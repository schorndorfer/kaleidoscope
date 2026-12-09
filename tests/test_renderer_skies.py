"""Every renderer's sun and moon stand where the core puts them, from anywhere (pl-8xw.4, .5).

The web viewer, Godot and the Blender scripts port core/sunlight.py (and the first two
core/moon.py) by hand. Reference frames don't notice a moon a degree out, so the numbers are
compared."""

import json
import re
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

from persian_light.core.moon import moon_direction
from persian_light.core.sunlight import sun_direction
from persian_light.core.world import Place
from persian_light.persia.world import SHIRAZ

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")
PLACES = [SHIRAZ, Place("Dunedin", -45.9, 170.5), Place("Tromso", 69.6, 19.0)]
MOMENTS = [
    {"year": year, "day": day, "hour": hour, "place": asdict(place)}
    for place in PLACES
    for year, day, hour in [(1876, 172, 9.0), (1876, 363, 22.8), (1900, 80, 15.5), (2026, 300, 3.0)]
]


def web_skies():
    if not (ROOT / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    command = ["node", str(ROOT / "tools" / "web_sky.mjs"), json.dumps(MOMENTS)]
    run = subprocess.run(command, capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def godot_skies():
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    script = str(ROOT / "tools" / "godot_sky.gd")
    command = [GODOT, "--headless", "--path", ROOT / "godot", "--script", script, "--"]
    run = subprocess.run(
        [*command, json.dumps(MOMENTS)], capture_output=True, text=True, timeout=120
    )
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL skies ")]
    assert lines, run.stdout + run.stderr
    return json.loads(lines[0].removeprefix("PL skies "))


# Godot's vectors are single precision.
@pytest.fixture(
    scope="module", params=[(web_skies, 1e-6), (godot_skies, 1e-5)], ids=["web", "godot"]
)
def skies(request):
    read, tolerance = request.param
    return read(), tolerance


def to_engine(v):
    """The renderers' z points south (core/frame.py)."""
    return np.array([v[0], v[1], -v[2]])


def test_the_sun_agrees(skies):
    seen, tolerance = skies
    for m, s in zip(MOMENTS, seen, strict=True):
        expected = to_engine(sun_direction(m["hour"], m["day"], m["place"]["latitude"]))
        assert np.allclose(s["sun"], expected, atol=tolerance), m


def test_the_moon_agrees(skies):
    seen, tolerance = skies
    for m, s in zip(MOMENTS, seen, strict=True):
        expected = to_engine(moon_direction(m["day"], m["hour"], m["year"], Place(**m["place"])))
        assert np.allclose(s["moon"], expected, atol=tolerance), m


@pytest.fixture
def blender_sun(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "blender"))
    monkeypatch.delitem(sys.modules, "sunlight", raising=False)
    import sunlight

    return sunlight


def test_blenders_sun_agrees(blender_sun):
    for m in MOMENTS:
        latitude = m["place"]["latitude"]
        expected = to_engine(sun_direction(m["hour"], m["day"], latitude))
        seen = blender_sun.sun_direction(m["hour"], m["day"], latitude)
        assert np.allclose(seen, expected, atol=1e-9), m


def test_blender_takes_the_latitude_from_the_layouts_world(blender_sun, tmp_path):
    worlds = [{"id": "a", "place": {"latitude": 1.5}}, {"id": "b", "place": {"latitude": -45.9}}]
    (tmp_path / "manifest.json").write_text(json.dumps({"worlds": worlds}))
    assert blender_sun.latitude_of(tmp_path / "b" / "layouts" / "x.json") == -45.9
    with pytest.raises(SystemExit, match="--latitude"):
        blender_sun.latitude_of(tmp_path / "c" / "layouts" / "x.json")


COMMENTS = {
    ".ts": r"/\*.*?\*/|(?<!:)//[^\n]*",
    ".gd": r"#[^\n]*",
    ".py": r'""".*?"""|#[^\n]*',
}


@pytest.mark.parametrize("folder", ["web/src", "godot", "blender"])
def test_renderers_name_no_world(folder):
    """Comments may say what a thing was made for; code may not depend on it."""
    paths = [p for p in (ROOT / folder).iterdir() if p.suffix in COMMENTS]
    assert paths
    for path in paths:
        code = re.sub(COMMENTS[path.suffix], "", path.read_text(), flags=re.S)
        found = re.findall(
            r"shiraz_?l\w+|over_?shiraz|persia/|['\"]persia['\"]|nasir-al-mulk|29\.6|\b1876\b"
            r"|hammam-|muqarnas-iwan|dome-chamber",
            code,
            flags=re.I,
        )
        assert not found, f"{path.name}: {found}"
