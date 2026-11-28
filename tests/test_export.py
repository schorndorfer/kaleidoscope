import xml.etree.ElementTree as ET

import numpy as np
import pytest
from shapely.geometry import Point

from persian_light.persia.glass import GlassDesign, render_glass
from persian_light.persia.pattern import star_pattern
from persian_light.persia.svg import pattern_svg
from persian_light.persia.windows import GLASS_HALL_PANEL, ArchWindow

NS = "{http://www.w3.org/2000/svg}"


@pytest.mark.parametrize("construction", [False, True])
def test_svg_is_valid_and_layered(construction):
    bounds = (0, 0, 6, 4)
    cells = star_pattern("4.8.8", 62, bounds)
    root = ET.fromstring(pattern_svg(cells, bounds, "Shiraz", construction=construction))
    ids = {g.get("id") for g in root.iter(f"{NS}g")}
    assert {"fills", "lead"} <= ids
    assert ("construction" in ids) == construction
    assert root.get("width") == "240" and root.get("height") == "160"


def test_arch_outline_shape():
    win = ArchWindow(0.0, 1.0, 4.0, 3.0)
    o = win.outline()
    assert o[:, 0].min() == pytest.approx(-2.0) and o[:, 0].max() == pytest.approx(2.0)
    assert o[:, 1].max() == pytest.approx(win.apex, abs=1e-9)
    assert win.apex == pytest.approx(3.0 + 0.6708 * 4.0, abs=1e-3)
    assert win.polygon().is_valid


@pytest.fixture(scope="module")
def glass():
    return render_glass(GLASS_HALL_PANEL, GlassDesign("4.8.8", 62, "Shiraz"), supersample=1)


def test_glass_size_and_mode(glass):
    assert glass.mode == "RGBA"
    assert glass.size == GLASS_HALL_PANEL.size_px == (5600, 1080)


def test_glass_is_opaque_inside_windows_and_clear_outside(glass):
    panel = GLASS_HALL_PANEL
    alpha = np.asarray(glass.getchannel("A"))
    win = panel.windows[1]
    inside = panel.to_px(np.array([[win.center_x + 0.3, win.spring + 0.5]]))[0].astype(int)
    between = panel.to_px(np.array([[-2.5, 3.0]]))[0].astype(int)  # wall between two arches
    assert alpha[inside[1], inside[0]] == 255
    assert alpha[between[1], between[0]] == 0
    assert not win.polygon().contains(Point(-2.5, 3.0))


def test_glass_uses_palette_colours(glass):
    rgb = np.asarray(glass.convert("RGB"))[np.asarray(glass.getchannel("A")) == 255]
    assert rgb.std(axis=0).min() > 20  # many colours, not a flat fill


@pytest.mark.parametrize(
    "design", [GlassDesign("4.8.8", 62, "Shiraz"), GlassDesign("girih", 54, "Kashan")]
)
def test_glass_design_is_the_same_at_any_resolution(design):
    import dataclasses

    from PIL import Image

    one = dataclasses.replace(
        GLASS_HALL_PANEL, x0=-2.0, x1=2.0, windows=GLASS_HALL_PANEL.windows[3:4], px_per_m=100
    )
    a = render_glass(one, design)
    b = render_glass(dataclasses.replace(one, px_per_m=200), design)
    b = b.resize(a.size, Image.Resampling.LANCZOS)

    # Same stars, same sizes in metres, same colours: only the detail differs. Compare what's
    # visible (colour weighted by opacity); colour under transparent pixels doesn't matter.
    def seen(img):
        rgba = np.asarray(img, dtype=float)
        return rgba[..., :3] * rgba[..., 3:] / 255

    assert np.abs(seen(a) - seen(b)).mean() < 4


def test_girih_svg_layers():
    from shapely.geometry import box

    from persian_light.persia.girih import grow_patch
    from persian_light.persia.svg import girih_svg

    bounds = (-3.0, -2.0, 3.0, 2.0)
    tiles = grow_patch(box(*bounds), center=(0.0, 0.0))
    root = ET.fromstring(girih_svg(tiles, bounds, "Isfahan", construction=True))
    ids = {g.get("id") for g in root.iter(f"{NS}g")}
    assert {"fills", "straps", "tiles"} <= ids


def test_girih_glass():
    img = render_glass(GLASS_HALL_PANEL, GlassDesign("girih", 54, "Kashan"), supersample=1)
    alpha = np.asarray(img.getchannel("A"))
    assert img.size == (5600, 1080)
    assert (alpha == 255).mean() > 0.4
    rgb = np.asarray(img.convert("RGB"))[alpha == 255] // 32  # coarse colour bins
    assert len(np.unique(rgb, axis=0)) >= 5  # ground, strap lead and several shapes
