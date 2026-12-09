"""The sky belongs to every world, and is seen from each one's own place (pl-8xw.3)."""

import ast
import inspect
import json
import pathlib
from dataclasses import replace

import numpy as np
import pytest
from test_world import HUT

import persian_light.core
from persian_light import cli
from persian_light.core import moon, stars, sunlight
from persian_light.core.world import Place

DUNEDIN = Place("Dunedin", latitude=-45.9, longitude=170.5)


@pytest.mark.parametrize(
    "function",
    [
        sunlight.sun_direction,
        stars.horizon_matrix,
        moon.universal_time,
        moon.moon,
        moon.moon_direction,
    ],
)
def test_nothing_in_the_sky_has_a_default(function):
    for parameter in inspect.signature(function).parameters.values():
        assert parameter.default is inspect.Parameter.empty, parameter.name


def test_core_code_names_no_place():
    """Docstrings may say what a thing was made for; code may not depend on it."""
    for path in pathlib.Path(persian_light.core.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            name = getattr(node, "id", None) or getattr(node, "name", None) or ""
            assert "shiraz" not in str(name).lower(), f"{path.name}: {name}"


def test_south_of_the_tropics_the_noon_sun_stands_north():
    x, y, z = sunlight.sun_direction(12.0, 172, DUNEDIN.latitude)
    assert z > 0 and abs(x) < 1e-9  # north is +z in the plan
    assert np.degrees(np.arcsin(y)) == pytest.approx(90 - 45.9 - 23.44, abs=0.5)


def test_south_of_the_equator_the_southern_pole_is_up():
    north_pole = stars.equatorial(0, 90)
    v = stars.horizon_matrix(172, 22.0, DUNEDIN.latitude) @ north_pole
    assert np.degrees(np.arcsin(v[1])) == pytest.approx(-45.9)


def test_the_moon_is_the_same_moon_from_anywhere_at_one_moment():
    """The same instant is a different solar hour at each longitude, but one moon."""
    here = moon.moon(100, 12.0, 1900, longitude=0.0)
    there = moon.moon(100, 18.0, 1900, longitude=90.0)
    assert (here.ra, here.dec) == pytest.approx((there.ra, there.dec))


def build(worlds, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "WORLDS", worlds)
    return json.loads(cli.build_assets(tmp_path).read_text())


def test_every_world_shares_one_sky(tmp_path, monkeypatch):
    worlds = (HUT, replace(HUT, id="other-hut"))
    assets = build(worlds, tmp_path, monkeypatch)["assets"]
    sky = [a for a in assets if a["kind"] in ("stars", "clouds", "moon")]
    assert [(a["world"], a["path"]) for a in sky] == [
        ("shared", "shared/sky/stars.bin"),
        ("shared", "shared/sky/clouds.png"),
        ("shared", "shared/sky/moon.png"),
    ]
    assert all((tmp_path / a["path"]).is_file() for a in sky)


def test_the_shared_sky_says_nothing_of_a_place(tmp_path, monkeypatch):
    for a in build((HUT,), tmp_path, monkeypatch)["assets"]:
        if a["world"] == "shared":
            assert not {"latitude", "longitude", "default_year"} & a["params"].keys()


def test_no_world_can_be_called_shared():
    with pytest.raises(ValueError, match="shared"):
        replace(HUT, id="shared")
