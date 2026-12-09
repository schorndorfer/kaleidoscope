"""What a world is, as data (core/world.py, pl-8xw.2)."""

import json
from dataclasses import replace

import pytest
import trimesh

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
    assert {(a["world"], a["path"]) for a in assets if a["world"] != "shared"} == {
        ("test-hut", "test-hut/hut.json"),
        ("test-hut", "test-hut/shade.png"),
    }
    assert (tmp_path / "test-hut" / "hut.json").is_file()


def test_every_file_an_entry_names_is_found_from_the_manifest(tmp_path, monkeypatch):
    """However deep in the entry: a window's mask, a façade's recess images."""

    def write(out_dir):
        entries = build_hut(out_dir)
        (out_dir / "mask.png").write_bytes(b"")
        more = {"mask": "mask.png", "deep": {"images": ["mask.png"], "note": "mask"}}
        return [*entries[:-1], {**entries[-1], **more}]

    shade = build(replace(HUT, build=write), tmp_path, monkeypatch)["assets"][-1]
    assert shade["mask"] == "test-hut/mask.png"
    assert shade["deep"] == {"images": ["test-hut/mask.png"], "note": "mask"}


def test_an_entry_without_its_file_fails(tmp_path, monkeypatch):
    def write(out_dir):
        return [*build_hut(out_dir), {"id": "lost", "kind": "texture", "path": "lost.png"}]

    with pytest.raises(ValueError, match="test-hut: no file lost.png"):
        build(replace(HUT, build=write), tmp_path, monkeypatch)


def test_meshes_get_their_bounds(tmp_path, monkeypatch):
    def write(out_dir):
        entries = build_hut(out_dir)
        (out_dir / "box.glb").write_bytes(trimesh.creation.box((1, 2, 3)).export(file_type="glb"))
        return [*entries, {"id": "box", "kind": "mesh", "path": "box.glb"}]

    box = build(replace(HUT, build=write), tmp_path, monkeypatch)["assets"][-1]
    assert box["bounds"] == [[-0.5, -1.0, -1.5], [0.5, 1.0, 1.5]]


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


def test_a_roof_the_space_does_not_have_fails(tmp_path, monkeypatch):
    """A misspelt roof would otherwise just never come off."""

    def build_roofed(nodes):
        def write(out_dir):
            entries = build_hut(out_dir)
            roofs = [{"node": "hut/ceiling", "cutaway": True}]
            hut = {"id": "hut", "views": [{"id": "door"}], "roofs": roofs}
            (out_dir / "hut.json").write_text(json.dumps(hut))
            scene = trimesh.Scene()
            for name in nodes:
                scene.add_geometry(trimesh.creation.box(), node_name=name, geom_name=name)
            (out_dir / "hut.glb").write_bytes(scene.export(file_type="glb"))
            return [*entries, {"id": "hut-space", "kind": "space", "path": "hut.glb"}]

        return write

    build(replace(HUT, build=build_roofed(["hut/ceiling"])), tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="test-hut: no roof 'hut/ceiling' in hut-space"):
        build(replace(HUT, build=build_roofed(["hut/floor"])), tmp_path, monkeypatch)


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


def test_persia_is_shiraz_in_1876():
    """The renderers still hold their own copies of these (until pl-8xw.4 and pl-8xw.5)."""
    assert cli.WORLDS == (PERSIA,)
    assert PERSIA.id == "persia"
    assert PERSIA.place == Place("Shiraz", latitude=29.6, longitude=52.5425)
    assert PERSIA.year == 1876
