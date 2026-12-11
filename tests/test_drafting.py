"""The drafting table (pl-aul.1): where it stands, its mesh, and the data the viewer draws from."""

from __future__ import annotations

import numpy as np
import pytest
from shapely.geometry import Point

from persian_light.core.geometry import regular_polygon
from persian_light.core.tilings import TILINGS, archimedean
from persian_light.persia import build, drafting
from persian_light.persia.hankin import hankin
from persian_light.persia.palettes import PALETTES


@pytest.fixture(scope="module")
def layout():
    return build._layout()


def test_table_stands_in_the_glass_hall(layout):
    placed = [o for o in layout.objects if o.asset == drafting.ASSET]
    assert len(placed) == 1
    x, y, z = placed[0].position
    hall = layout.room("hall")
    assert hall.polygon.contains(Point(x, z)) and y == hall.level


def test_table_is_walked_round_and_reachable(layout):
    walkable = layout.walkable()
    x, _, z = drafting.POSITION
    assert not walkable.contains(Point(x, z))  # you can't walk through it
    # You can stand at its south side, within reach of the viewer's 1.7 m.
    assert walkable.contains(Point(x, z + drafting.DEPTH / 2 + 0.6))


def test_table_clear_of_the_hall_columns(layout):
    table = Point(drafting.POSITION[0], drafting.POSITION[2]).buffer(
        np.hypot(drafting.WIDTH, drafting.DEPTH) / 2
    )
    for c in layout.all_columns():
        assert not table.intersects(Point(c.center).buffer(c.radius)), c.center


def test_table_mesh():
    mesh = drafting.table_mesh()
    top = mesh.vertices[:, 2].max()
    assert top == pytest.approx(drafting.HEIGHT)
    assert mesh.vertices[:, 2].min() == pytest.approx(0.0)
    assert np.ptp(mesh.vertices[:, 0]) == pytest.approx(drafting.WIDTH)
    assert np.ptp(mesh.vertices[:, 1]) == pytest.approx(drafting.DEPTH)
    assert set(mesh.face_parts) == {"board", "legs"}


def test_data_carries_every_tiling_and_palette():
    data = drafting.to_json()
    assert list(data["tilings"]) == list(TILINGS)
    assert data["palettes"] == {k: list(v) for k, v in PALETTES.items()}
    for name, t in data["tilings"].items():
        spec = archimedean(name)
        assert t["a"] == list(spec.a) and len(t["shapes"]) == len(spec.shapes)
        assert 0 < t["default_angle"] < 90


def test_reference_stars_are_the_cores():
    """What the viewer's port is checked against: the core's own stars."""
    data = drafting.to_json()
    ref = data["reference"]
    assert len(ref) == sum(len(archimedean(n).shapes) for n in TILINGS) * len(
        drafting.REFERENCE_ANGLES
    )
    for r in ref[:: max(1, len(ref) // 12)]:
        s = archimedean(r["tiling"]).shapes[r["shape"]]
        star = hankin(regular_polygon(s.offset, s.sides, s.circumradius, s.start_angle), r["angle"])
        assert np.allclose(star.inner, r["inner"], atol=1e-8)
        assert np.allclose(star.midpoints, r["midpoints"], atol=1e-8)


def test_girih_patch_covers_the_sheet():
    """The girih the table draws (pl-aul.2): a patch covering the sheet at the viewer's
    scale, its straps leaving edge midpoints, its regions coloured from a palette."""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union

    g = drafting.to_json()["girih"]
    assert g["strap_angle"] == 54.0
    tiles = [Polygon(t["vertices"]) for t in g["tiles"]]
    # The sheet, in edges, with the decagon 70 px round at a millimetre a pixel.
    k = 70 / g["radius"]
    w, d = (drafting.WIDTH - 0.08) * 1000 / k, (drafting.DEPTH - 0.08) * 1000 / k
    assert unary_union(tiles).buffer(1e-3).contains(box(-w / 2, -d / 2, w / 2, d / 2))
    for t in g["tiles"][:20]:
        v = np.asarray(t["vertices"])
        mids = (v + np.roll(v, -1, axis=0)) / 2
        for a, _ in t["straps"]:
            assert np.min(np.linalg.norm(mids - a, axis=1)) < 2e-3
    slots = drafting.to_json()["girih_slots"]
    assert {r["slot"] for r in g["regions"]} <= set(slots.values())
    assert all(0 <= s < len(c) for s in slots.values() for c in PALETTES.values())


def test_window_mask_and_frame_match_the_glass():
    """A pattern drawn at the table goes into the hall's windows (pl-aul.3) through the
    window's mask and frame: where the mask says glass and no frame lies over it, the
    core's own glass is opaque; outside both, it's clear."""
    from persian_light.persia.glass import GlassDesign, render_glass, window_mask_and_frame
    from persian_light.persia.windows import GLASS_HALL_PANEL

    mask, frame, _ = window_mask_and_frame(GLASS_HALL_PANEL)
    glass = np.asarray(
        render_glass(GLASS_HALL_PANEL, GlassDesign("4.8.8", 62, "Shiraz"), supersample=1)
    )
    m, f = np.asarray(mask)[..., 3], np.asarray(frame)[..., 3]
    assert mask.size == frame.size == GLASS_HALL_PANEL.size_px
    assert glass[..., 3][(m > 0) & (f == 0)].min() == 255
    assert glass[..., 3][(m == 0) & (f == 0)].max() == 0
    assert f.max() == 255  # the frame is there


def test_each_east_window_has_its_own_strip_of_the_glass(layout):
    """pl-0z9.2: the table sets one window at a time. The core says which strip of the panel's
    picture is which window, north to south; each holds one arch's glass whole."""
    from persian_light.persia.glass import window_mask_and_frame
    from persian_light.persia.nasir_al_mulk import HALL_EAST
    from persian_light.persia.windows import GLASS_HALL_PANEL

    strips = drafting.window_strips(layout)
    assert len(strips) == len(GLASS_HALL_PANEL.windows) - len(GLASS_HALL_PANEL.doors) == 6
    across = sorted(strips, key=lambda s: s["u0"])
    assert across[0]["u0"] == 0 and across[-1]["u1"] == 1
    for a, b in zip(across, across[1:], strict=False):
        assert a["u1"] == pytest.approx(b["u0"])  # side by side, the whole panel between them
    mask, _, _ = window_mask_and_frame(GLASS_HALL_PANEL)
    glass = np.asarray(mask)[..., 3] > 0  # (the orosi's woodwork runs on between them: the
    # same frame goes back over every strip)
    w = glass.shape[1]
    plane = layout.room("hall").wall_plane(HALL_EAST)
    norths = []
    for s in strips:
        i0, i1 = round(s["u0"] * w), round(s["u1"] * w)
        cols = glass[:, i0:i1].any(axis=0)
        assert (
            cols.any() and not cols[0] and not cols[-1]
        )  # an arch's glass inside, none at the edges
        x = drafting.picture_x(  # the picture's column → the plan's wall (mirrored)
            GLASS_HALL_PANEL.x0
            + (s["u0"] + s["u1"]) / 2 * (GLASS_HALL_PANEL.x1 - GLASS_HALL_PANEL.x0)
        )
        norths.append(plane.to_world(x, 0.0)[2])
    assert norths == sorted(norths, reverse=True)  # the first is the northernmost


def test_the_head_shows_the_pattern():
    """pl-0z9.4: a window set at the table takes its pattern in its arch head too: the head
    image is the frame without the sunburst. Above the transom, inside the arch and clear of
    its outline, it's open glass; below, it's the frame as it was."""
    from persian_light.persia.glass import window_mask_and_frame
    from persian_light.persia.windows import GLASS_HALL_PANEL as panel

    mask, frame, head = window_mask_and_frame(panel)
    m, f, h = (np.asarray(im)[..., 3] for im in (mask, frame, head))
    win = next(w for i, w in enumerate(panel.windows) if i not in panel.doors)
    ppm = panel.px_per_m
    u = round((win.center_x - panel.x0) * ppm)
    above = [
        round((panel.y1 - y) * ppm) for y in (win.spring + 0.3, win.spring + 0.8, win.spring + 1.2)
    ]
    for v in above:
        assert m[v, u + 7] == 255 and h[v, u + 7] == 0  # glass, open (between the old spokes)
    below = round((panel.y1 - win.spring + 0.1) * ppm)
    assert (h[below:] == f[below:]).all()
    assert (np.asarray(head)[..., 3] > 0).sum() < (f > 0).sum()  # less carpentry than before


def test_the_strips_are_named_where_the_renderers_show_them(layout):
    """The renderers carry the layout into their frame (z south, core/frame.py), each wall
    running the other way, while its glass picture reads as authored. So a strip's place is
    where the exported wall puts it: the first must be the northernmost there (north = -z)."""
    from persian_light.core.frame import to_engine

    engine = to_engine(layout)
    hall = engine.room("hall")
    (east,) = (w for w, os in hall.openings.items() if any(o.id == "hall-east-glass" for o in os))
    (glass,) = (o for o in hall.openings[east] if o.id == "hall-east-glass")
    plane, panel = hall.wall_plane(east), glass.panel
    zs = []
    for s in drafting.window_strips(layout):
        x = panel.x0 + (s["u0"] + s["u1"]) / 2 * (panel.x1 - panel.x0)
        zs.append(plane.to_world(x, 0.0)[2])
    assert zs == sorted(zs)  # north (-z) first
