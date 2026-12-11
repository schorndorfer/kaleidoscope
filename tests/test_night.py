"""Nights (pl-df8, pl-8sx): the sky lights the shade, the stars come out, the eyes open; and the
web viewer's are Godot's."""

import json
import math
import subprocess
from dataclasses import asdict
from pathlib import Path

import pytest

from persian_light.core.lamplight import night_level, night_of
from persian_light.persia.world import SHIRAZ

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")
SUN = 5 / math.pi  # space.gd's


# Noon; dusk; the full moon of 29 December 1876, high; and two weeks before it, no moon.
MOMENTS = [
    {"year": 1876, "day": day, "hour": hour, "place": asdict(SHIRAZ)}
    for day, hour in [(172, 12), (172, 19.2), (364, 23), (349, 23)]
]


@pytest.fixture(scope="module")
def nights():
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    script = ROOT / "tools" / "godot_night.gd"
    command = [GODOT, "--headless", "--path", ROOT / "godot", "--script", script, "--"]
    run = subprocess.run(
        [*map(str, command), json.dumps(MOMENTS)], capture_output=True, text=True, timeout=60
    )
    lines = [x for x in run.stdout.splitlines() if x.startswith("PL night ")]
    assert lines, run.stdout + run.stderr
    return json.loads(lines[0].removeprefix("PL night "))


def luminance(rgb):
    return sum(w * c for w, c in zip((0.2126, 0.7152, 0.0722), rgb, strict=True))


def test_by_day_nothing_changes(nights):
    noon = nights[0]
    assert noon["sky"] == [0, 0, 0]
    assert (noon["moonlight"], noon["eyes"], noon["stars"]) == (0, 1, 0)


def test_moonlit_shade_is_lit_but_deeper_than_the_days(nights):
    """Never black, and never the day's full share, which looks like an overcast afternoon."""
    full = nights[2]
    assert full["moon_altitude"] > 45
    night, day = (luminance(full[k]) for k in ("sky", "day_sky"))
    assert 0.2 < (night / full["moonlight"]) / (day / SUN) < 0.7


def test_without_a_moon_there_is_starlight(nights):
    full, dark = nights[2:]
    assert dark["moonlight"] == 0
    assert 0 < max(dark["sky"]) < max(full["sky"])


def test_the_stars_come_out_and_moonlight_hides_the_faintest(nights):
    full, dark = nights[2:]
    assert full["stars"] == dark["stars"] == 1
    assert full["faintest"] < dark["faintest"] <= 6.5


def test_the_eyes_open_at_night(nights):
    assert nights[2]["eyes"] > 2


def test_the_web_viewers_nights_are_the_same(nights):
    if not (ROOT / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    command = ["node", str(ROOT / "tools" / "web_sky.mjs"), json.dumps(MOMENTS)]
    run = subprocess.run(command, capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr
    for godot, sky in zip(nights, json.loads(run.stdout), strict=True):
        web = sky["night"]
        # The web's light is measured against the sun's.
        assert web["moonlight"] * SUN == pytest.approx(godot["moonlight"], abs=1e-5)
        assert [c * SUN for c in web["sky"]] == pytest.approx(godot["sky"], abs=1e-5)
        assert [c * SUN for c in web["skySeen"]] == pytest.approx(godot["sky_seen"], abs=1e-5)
        for key in ("eyes", "stars", "faintest"):
            assert web[key] == pytest.approx(godot[key], abs=1e-3)


def test_the_lamps_burn_alike_in_godot_and_the_web(nights):
    """Each night's lamp level (core/lamplight.py), as both renderers draw it from the date."""
    if not (ROOT / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    command = ["node", str(ROOT / "tools" / "web_sky.mjs"), json.dumps(MOMENTS)]
    run = subprocess.run(command, capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr
    for m, godot, sky in zip(MOMENTS, nights, json.loads(run.stdout), strict=True):
        level = night_level(night_of(m["day"], m["hour"]))
        assert godot["lamps"] == pytest.approx(level, abs=1e-9)
        assert sky["lamps"] == pytest.approx(level, abs=1e-9)
