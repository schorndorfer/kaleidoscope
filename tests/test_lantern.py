"""The drafting table's lamp (pl-0z9.10): a hanging fānūs over the table's corner whose glass is
the last design drawn at the table, its light coloured by the glass the ray to the flame
crosses. docs/superpowers/specs/2026-12-12-drafting-lamp-design.md."""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Point

from persian_light.core.tilings import archimedean
from persian_light.persia import build, drafting, lantern
from persian_light.persia.palettes import PALETTES


@pytest.fixture(scope="module")
def layout():
    return build._layout()


def _manifest(built_manifest) -> dict:
    return {a["id"]: a for a in json.loads(built_manifest.read_text())["assets"]}


def test_it_hangs_over_the_tables_corner():
    x, y, z = lantern.position()
    assert y == pytest.approx(1.4)
    assert x == pytest.approx(drafting.POSITION[0] + drafting.WIDTH / 2 - 0.2)
    assert z == pytest.approx(drafting.POSITION[2] - drafting.DEPTH / 2 + 0.2)


def test_level_rays_cross_the_glass_at_the_flames_height():
    fx, fy, fz = lantern.flame()
    a = math.pi / 8  # the middle of the first pane
    kind, u, v = lantern.glass_at((fx + 3 * math.cos(a), fy, fz + 3 * math.sin(a)))
    assert kind == "glass" and v == pytest.approx(0.17 / 0.5) and u == pytest.approx(1 / 16)


def test_u_runs_once_round_and_is_continuous_across_posts():
    fx, fy, fz = lantern.flame()
    us = [
        lantern.glass_at((fx + math.cos(a), fy, fz + math.sin(a)))[1]
        for a in np.linspace(0, 2 * math.pi, 801)[:-1]
    ]
    steps = np.diff(us)
    assert us[0] == pytest.approx(0.0) and (steps > 0).all()  # once round, from the +x post
    assert steps.max() < 2 / 800  # no jumps at the posts


def test_straight_up_is_the_cap_and_straight_down_the_open_base():
    fx, fy, fz = lantern.flame()
    assert lantern.glass_at((fx, fy + 2, fz))[0] == "cap"
    assert lantern.glass_at((fx, 0.0, fz)) == ("base", 0.0, 0.0)
    assert lantern.glass_at((fx, fy, fz)) is None


def test_steep_rays_leave_through_the_cap_or_the_base_not_the_glass():
    fx, fy, fz = lantern.flame()
    above = lantern.glass_at((fx + 0.1, fy + 3, fz))
    below = lantern.glass_at((fx + 0.1, fy - 3, fz))
    assert above[0] == "cap" and 0 <= above[1] < 1 and 0 <= above[2] <= 1
    assert below == ("base", 0.0, 0.0)


def test_the_walker_cannot_walk_into_it(layout):
    walkable = layout.walkable()
    x, _, z = lantern.position()
    for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
        assert not walkable.contains(Point(x + 0.22 * math.cos(a), z + 0.22 * math.sin(a)))


def test_the_panes_carry_the_glass_coordinates():
    mesh = lantern.lantern_mesh(chain=3.0)
    glass = [i for i, p in enumerate(mesh.face_parts) if p == lantern.GLASS_ASSET]
    assert glass and mesh.uvs is not None
    flame = np.array(lantern.flame())
    for f in glass[:: max(1, len(glass) // 20)]:
        corners = mesh.vertices[mesh.faces[f]]  # plan frame, origin at the flame, z up
        middle = corners.mean(axis=0)
        point = flame + 4 * np.array([middle[0], middle[2], middle[1]])  # map frame, y up
        kind, u, v = lantern.glass_at(tuple(point))
        uv = mesh.uvs[mesh.faces[f]].mean(axis=0)
        assert kind == "glass"
        assert uv[0] == pytest.approx(u, abs=0.02) and uv[1] == pytest.approx(v, abs=0.02)


def test_the_strip_closes_round_the_lantern_for_periodic_tilings():
    w, _ = lantern.strip_px()
    for tiling in ("4.4.4.4", "6.6.6", "4.8.8"):
        radius = lantern.strip_radius(tiling, 1.0)
        spec = archimedean(tiling)
        period = math.hypot(*spec.a) * (radius / archimedean_radius(tiling))
        assert w / period == pytest.approx(round(w / period), abs=1e-9)
        assert round(w / period) >= 1


def archimedean_radius(tiling: str) -> float:
    """The largest polygon's circumradius at unit edge."""
    from persian_light.persia.pattern import edge_for_radius

    return 1.0 / edge_for_radius(tiling, 1.0)


def test_the_opening_design_is_the_tables():
    d = lantern.OPENING  # drafting.ts and drafting.gd open on 4.8.8
    assert d.tiling == "4.8.8" and d.palette == next(iter(PALETTES))
    assert d.contact_angle == drafting.tiling_json("4.8.8")["default_angle"]


def test_the_ports_are_given_the_lantern(built_manifest):
    assets = _manifest(built_manifest)
    params = assets["drafting-lantern"]["params"]
    keys = {"flame", "radius", "glass", "sides", "pane_bottom", "cap", "strip", "table_top"}
    assert set(params) >= keys
    assert params["strip"] == list(lantern.strip_px())
    fx, fy, fz = lantern.flame()
    assert params["flame"] == pytest.approx([fx, fy, -fz])  # the engine frame: z south
    assert assets["drafting-lantern-glass"]["path"].endswith(".png")
    assert (built_manifest.parent / assets["drafting-lantern-glass"]["path"]).is_file()


def test_the_exported_panes_are_textured_with_their_glass(built_manifest):
    import trimesh

    scene = trimesh.load(
        built_manifest.parent / _manifest(built_manifest)["drafting-lantern"]["path"]
    )
    panes = scene.geometry[lantern.GLASS_ASSET]
    assert panes.visual.uv is not None and len(panes.visual.uv) == len(panes.vertices)
    assert panes.visual.material.baseColorTexture.size == lantern.strip_px()


@pytest.fixture(scope="module")
def port_cases(built_manifest):
    """Points round the lantern (map frame) and where their rays leave it, by the core: seeded
    directions at 0.5–6 m, straight up and down, and toward the eight posts."""
    rng = np.random.default_rng(10)
    fx, fy, fz = lantern.flame()
    dirs = list(rng.normal(size=(380, 3)))
    dirs += [np.array([0, 1, 0]), np.array([0, -1, 0])]
    dirs += [
        np.array([math.cos(k * math.pi / 4), 0.1, math.sin(k * math.pi / 4)]) for k in range(8)
    ]
    dirs += [
        np.array([math.cos(k * math.pi / 4 + 1e-7), -0.2, math.sin(k * math.pi / 4 + 1e-7)])
        for k in range(8)
    ]
    dirs += [np.array([0.3, 2.0, -0.1]), np.array([-0.2, -4.0, 0.05])]
    points = []
    for i, d in enumerate(dirs):
        d = d / np.linalg.norm(d)
        r = 0.5 + 5.5 * (i % 23) / 22
        points.append((fx + r * d[0], fy + r * d[1], fz + r * d[2]))
    expected = [lantern.glass_at(p) for p in points]
    engine = [[p[0], p[1], -p[2]] for p in points]  # the renderers' frame: z south
    params = _manifest(built_manifest)["drafting-lantern"]["params"]
    return {"params": params, "points": engine}, expected


def _maps_alike(got, expected):
    assert len(got) == len(expected)
    for i, (g, e) in enumerate(zip(got, expected, strict=True)):
        if e is None or g is None:
            assert g == e, f"case {i}: port {g}, core {e}"
            continue
        assert g[0] == e[0], f"case {i}: {g} != {e}"
        du = abs(g[1] - e[1])
        assert min(du, 1 - du) <= 1e-4 and abs(g[2] - e[2]) <= 1e-4, f"case {i}: {g} != {e}"


def test_the_web_viewer_maps_the_glass_the_same(port_cases):
    if not (Path(__file__).parents[1] / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    cases, expected = port_cases
    out = subprocess.run(
        ["node", "tools/web_lantern.mjs", json.dumps(cases)],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )
    _maps_alike(json.loads(out.stdout.strip().splitlines()[-1]), expected)


GODOT = "/Applications/Godot.app/Contents/MacOS/Godot"


def test_godot_maps_the_glass_the_same(port_cases, tmp_path):
    if not Path(GODOT).exists():
        pytest.skip("Godot isn't installed")
    cases, expected = port_cases
    (tmp_path / "cases.json").write_text(json.dumps(cases))
    out = subprocess.run(
        [GODOT, "--headless", "--path", "godot", "--script", "../tools/godot_lantern.gd", "--"]
        + [str(tmp_path / "cases.json")],
        capture_output=True,
        text=True,
        timeout=180,
    )
    line = next((x for x in out.stdout.splitlines() if x.startswith("PL lantern ")), None)
    assert line, out.stdout[-2000:] + out.stderr[-2000:]
    _maps_alike(json.loads(line.removeprefix("PL lantern ")), expected)


def test_the_space_model_textures_the_panes_too(built_manifest):
    """Godot loads the space as one model: the lantern's panes must come through it textured,
    with their UVs, so its glass can be swapped for the design drawn."""
    import trimesh

    space = _manifest(built_manifest)["nasir-al-mulk"]["path"]
    scene = trimesh.load(
        built_manifest.parent / space.replace("layouts/", "spaces/").replace(".json", ".glb")
    )
    panes = [g for name, g in scene.geometry.items() if lantern.GLASS_ASSET in name]
    assert panes, sorted(scene.geometry)[:40]
    assert all(g.visual.uv is not None for g in panes)


def _gltf_uvs(path, mesh_name):
    """A glb's mesh's TEXCOORD_0 as written in the file (top-left origin), before any loader
    flips it, with its positions."""
    import struct

    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20 : 20 + n])
    blob = data[20 + n + 8 :]

    def read(i, width):
        acc = gltf["accessors"][i]
        view = gltf["bufferViews"][acc["bufferView"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        return np.frombuffer(blob, "<f4", acc["count"] * width, start).reshape(-1, width)

    mesh = next(m for m in gltf["meshes"] if m.get("name") == mesh_name)
    prim = mesh["primitives"][0]["attributes"]
    return read(prim["POSITION"], 3), read(prim["TEXCOORD_0"], 2)


def test_the_panes_show_their_glass_the_way_up_their_light_takes_it(built_manifest):
    """The renderers' tints sample the glass at (u, 1 − v), top-left origin (the image's top row
    at the glass's top), as glTF and Godot read textures: the panes' UVs in the file must agree,
    or a design without a level mirror shows on the glass one way and on the walls the other."""
    path = built_manifest.parent / _manifest(built_manifest)["drafting-lantern"]["path"]
    positions, uvs = _gltf_uvs(path, lantern.GLASS_ASSET)
    y = positions[:, 1]  # engine frame, y up
    foot, top = y < y.min() + 1e-4, y > y.max() - 1e-4
    assert uvs[foot, 1] == pytest.approx(1.0, abs=1e-3)  # 1 − v at v = 0: the image's bottom row
    assert uvs[top, 1] == pytest.approx(0.0, abs=1e-3)


def test_the_web_viewer_reads_the_glass_unflipped():
    """three.js flips images on upload by default (uv 1 at the top row); the glass, like glTF's
    own textures, must not be, so its panes and its light keep the core's way up."""
    if not (Path(__file__).parents[1] / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    out = subprocess.run(
        ["node", "tools/web_lantern.mjs", "--texture"],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )
    texture = json.loads(out.stdout.strip().splitlines()[-1])
    assert texture == {"flipY": False, "wrapS": "repeat", "colorSpace": "srgb"}
