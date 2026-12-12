"""The drafting table's lamp (pl-0z9.10): a hanging fānūs over the table's corner whose glass is
the last design drawn at the table, its light coloured by the glass the ray to the flame
crosses. docs/superpowers/specs/2026-12-12-drafting-lamp-design.md."""

from __future__ import annotations

import json
import math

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
    glass = [i for i, p in enumerate(mesh.face_parts) if p == "glass-lantern"]
    assert glass and mesh.uvs is not None
    flame = np.array(lantern.flame())
    for f in glass[:: max(1, len(glass) // 20)]:
        corners = mesh.vertices[mesh.faces[f]]  # plan frame, origin at the flame, z up
        middle = corners.mean(axis=0)
        point = flame + 4 * np.array([middle[0], middle[2], middle[1]])  # map frame, y up
        kind, u, v = lantern.glass_at(tuple(point))
        uv = mesh.uvs[mesh.faces[f]].mean(axis=0)
        assert kind == "glass"
        assert uv[0] == pytest.approx(u, abs=0.02) and uv[1] == pytest.approx(1 - v, abs=0.02)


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
    d = lantern.OPENING
    assert d.tiling == "4.4.4.4" and d.palette == next(iter(PALETTES))
    assert d.contact_angle == drafting.tiling_json("4.4.4.4")["default_angle"]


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
