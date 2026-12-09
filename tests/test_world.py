"""What a world is, as data (core/world.py, pl-8xw.2)."""

import json
from dataclasses import replace

import pytest

from persian_light import cli
from persian_light.core.world import Place, Start, World
from persian_light.persia.world import PERSIA


def build_hut(out_dir):
    """A world of one layout and one shade, as files a build would leave."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "hut.json").write_text(json.dumps({"id": "hut", "views": [{"id": "door"}]}))
    (out_dir / "shade.png").write_bytes(b"")
    return [
        {"id": "hut", "kind": "layout", "path": "hut.json"},
        {"id": "plain", "kind": "shade", "path": "shade.png"},
    ]


HUT = World(
    id="test-hut",
    title="A Hut",
    place=Place("Nowhere", latitude=-45.0, longitude=170.0),
    year=1900,
    start=Start(space="hut", view="door", day=10, hour=6.5),
    shade="plain",
    license="CC0-1.0",
    build=build_hut,
)


def build(world, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "WORLDS", (world,))
    return json.loads(cli.build_assets(tmp_path).read_text())


def test_the_manifest_says_what_each_world_is(tmp_path, monkeypatch):
    assert build(HUT, tmp_path, monkeypatch)["worlds"] == [
        {
            "id": "test-hut",
            "title": "A Hut",
            "place": {"name": "Nowhere", "latitude": -45.0, "longitude": 170.0},
            "year": 1900,
            "start": {"space": "hut", "view": "door", "day": 10, "hour": 6.5},
            "shade": "plain",
            "license": "CC0-1.0",
        }
    ]


def test_a_worlds_assets_go_in_its_own_folder(tmp_path, monkeypatch):
    assets = build(HUT, tmp_path, monkeypatch)["assets"]
    assert {(a["world"], a["path"]) for a in assets} == {
        ("test-hut", "test-hut/hut.json"),
        ("test-hut", "test-hut/shade.png"),
    }
    assert (tmp_path / "test-hut" / "hut.json").is_file()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"start": replace(HUT.start, space="palace")}, "no layout 'palace'"),
        ({"start": replace(HUT.start, view="window")}, "no view 'window'"),
        ({"shade": "ornate"}, "no shade 'ornate'"),
    ],
)
def test_a_world_naming_something_it_did_not_build_fails(tmp_path, monkeypatch, change, message):
    with pytest.raises(ValueError, match=f"test-hut: {message}"):
        build(replace(HUT, **change), tmp_path, monkeypatch)


def test_two_worlds_cannot_share_an_id(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "WORLDS", (HUT, HUT))
    with pytest.raises(ValueError, match="two worlds are called test-hut"):
        cli.build_assets(tmp_path)


def test_impossible_places_and_times_are_refused():
    with pytest.raises(ValueError, match="latitude"):
        Place("Nowhere", latitude=91, longitude=0)
    with pytest.raises(ValueError, match="longitude"):
        Place("Nowhere", latitude=0, longitude=181)
    with pytest.raises(ValueError, match="day"):
        Start("hut", "door", day=366, hour=12)
    with pytest.raises(ValueError, match="hour"):
        Start("hut", "door", day=1, hour=24)


def test_an_id_must_work_as_a_folder_and_in_a_url():
    with pytest.raises(ValueError, match="id"):
        replace(HUT, id="A Hut/..")


def test_persia_stands_where_its_sky_is_computed():
    """The one definition agrees with what the core and renderers use until they read it."""
    from persian_light.core import moon, sunlight

    assert PERSIA.id == "persia"
    assert PERSIA.place.latitude == sunlight.SHIRAZ_LATITUDE
    assert PERSIA.place.longitude == moon.SHIRAZ_LONGITUDE
    assert PERSIA.year == moon.DEFAULT_YEAR
    assert cli.WORLDS == (PERSIA,)
