import numpy as np
import pytest
from shapely.geometry import Point, box

from persian_light.persia.carpets import CARPET_PALETTES, CarpetDesign, palette_rgb, render_carpet
from persian_light.persia.columns import ColumnSpec
from persian_light.persia.glass_hall import HALL_BAYS, glass_hall, hall_carpet_size

IDS = ("a", "b", "c")


@pytest.mark.parametrize("palette", list(CARPET_PALETTES))
def test_carpet_has_the_requested_size_and_is_symmetric(palette):
    design = CarpetDesign(palette, 2.0, 3.0, px_per_m=100, abrash=0)
    img = np.asarray(render_carpet(design)).astype(int)
    assert img.shape[:2] == (300, 200)

    # Lachak-toranj is mirror-symmetric across both axes. Compare 4 × 4 px block averages, so
    # one-pixel rasterization differences at shape edges don't count but a colour placed
    # asymmetrically does.
    def blocks(a):
        return a.reshape(a.shape[0] // 4, 4, a.shape[1] // 4, 4, 3).mean(axis=(1, 3))

    assert np.abs(blocks(img) - blocks(img[:, ::-1])).max() < 40
    assert np.abs(blocks(img) - blocks(img[::-1, :])).max() < 40
    assert np.abs(img - img[:, ::-1]).mean() < 3


def test_guard_outside_medallion_at_the_heart():
    design = CarpetDesign("kashan", 2.0, 3.0, px_per_m=100, abrash=0)
    img = np.asarray(render_carpet(design)).astype(int)
    colours = palette_rgb("kashan")
    # The outer guard stripe: its commonest colour (small rosettes sit on it), at the carpets'
    # real resolution, where the 5 cm stripe is wide enough to show its ground.
    fine = np.asarray(render_carpet(CarpetDesign("kashan", 2.0, 3.0, abrash=0)))
    stripe = fine[3:10, 40:470].reshape(-1, 3)
    values, counts = np.unique(stripe, axis=0, return_counts=True)
    assert np.abs(values[counts.argmax()].astype(int) - colours["guard"]).max() < 8
    assert np.abs(img[150, 100] - colours["guard"]).max() < 8  # the central rosette's heart


def test_abrash_bands_run_across_the_carpet():
    plain = np.asarray(render_carpet(CarpetDesign("isfahan", 2.0, 3.0, 100, abrash=0)), float)
    banded = np.asarray(render_carpet(CarpetDesign("isfahan", 2.0, 3.0, 100, abrash=0.05)), float)
    ratio = (banded + 1) / (plain + 1)
    rows = ratio.mean(axis=(1, 2))
    assert rows.std() > 0.01  # varies along the length...
    assert np.abs(ratio - rows[:, None, None]).mean() < 0.02  # ...but not across it


def test_every_bay_gets_a_carpet_clear_of_the_column_bases():
    layout = glass_hall(("glass",), IDS)
    assert len(layout.carpets) == len(HALL_BAYS.bays())
    plinth = ColumnSpec().base_width / 2
    for carpet in layout.carpets:
        x, z = carpet.center
        rug = box(
            x - carpet.width / 2, z - carpet.length / 2, x + carpet.width / 2, z + carpet.length / 2
        )
        for column in layout.all_columns():
            base = Point(column.center).buffer(plinth * np.sqrt(2))  # the square plinth's corners
            assert not rug.intersects(base)


def test_central_aisle_has_one_design_and_side_aisles_alternate():
    layout = glass_hall(("glass",), IDS)
    centre_x = (HALL_BAYS.xs[1] + HALL_BAYS.xs[2]) / 2
    centre = {c.asset for c in layout.carpets if c.center[0] == pytest.approx(centre_x)}
    sides = [c.asset for c in layout.carpets if c.center[0] != pytest.approx(centre_x)]
    assert centre == {"a"} and set(sides) == {"b", "c"}
    assert hall_carpet_size(HALL_BAYS) == (layout.carpets[0].width, layout.carpets[0].length)
