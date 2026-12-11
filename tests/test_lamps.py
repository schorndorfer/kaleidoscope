"""The lamps by night in the Glass Hall (pl-7n6), the dome chamber and the vestibule (pl-g4d):
where they hang, their meshes, and Godot's light."""

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from persian_light.core.frame import to_engine
from persian_light.core.lamplight import HIGH, LOW, STEP
from persian_light.persia import lamps
from persian_light.persia.glass_hall import HALL_BAYS, glass_hall
from persian_light.persia.nasir_al_mulk import DOME, nasir_al_mulk

ROOT = Path(__file__).parent.parent
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")
HALL = glass_hall(("glass",))


def test_one_hangs_over_every_bay_of_the_middle_aisle():
    assert len(HALL.lamps) == len(HALL_BAYS.zs) - 1 == 7
    for lamp, z0, z1 in zip(HALL.lamps, HALL_BAYS.zs[:-1], HALL_BAYS.zs[1:], strict=True):
        x, y, z = lamp.flame
        assert (x, z) == pytest.approx((0, (z0 + z1) / 2))
        assert y + lamps.BOTTOM > 2.2  # clear of a tall visitor's head
        assert lamp.room == "hall"


def test_each_is_drawn_where_it_burns():
    drawn = [o.position for o in HALL.objects if o.asset == lamps.ASSET]
    assert drawn == [lamp.flame for lamp in HALL.lamps]


def test_its_chain_reaches_the_vault():
    mesh = lamps.lamp_mesh(HALL_BAYS.crown() - lamps.FLAME_HEIGHT)
    assert lamps.FLAME_HEIGHT + mesh.vertices[:, 2].max() == pytest.approx(HALL_BAYS.crown())
    assert mesh.vertices[:, 2].min() == pytest.approx(lamps.BOTTOM)
    assert np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 1]).max() < 0.25


def test_a_pair_hangs_in_the_dome_chamber_either_side_of_the_way_in():
    space = nasir_al_mulk(("glass",))
    pair = [lamp for lamp in space.lamps if lamp.room == "dome"]
    cx, cz = DOME.center
    (x0, y0, z0), (x1, y1, z1) = sorted(lamp.flame for lamp in pair)
    assert x0 + x1 == pytest.approx(2 * cx)
    assert z0 == z1 == pytest.approx(cz)
    assert y0 == y1 == lamps.FLAME_HEIGHT
    drawn = [o.position for o in space.objects if o.asset == lamps.DOME_ASSET]
    assert drawn == [lamp.flame for lamp in pair]
    # Their chains reach the dome above them, and don't come out through it.
    r = x1 - cx
    above = DOME.drum_top + DOME.dome_rise * (1 - (r / DOME.half) ** 2) ** 0.5
    top = lamps.FLAME_HEIGHT + lamps.dome_chain(DOME)
    assert top == pytest.approx(above, abs=0.02)


def test_renderers_are_told_in_their_own_frame():
    engine = to_engine(HALL)
    told = engine.to_json()["lamps"]
    assert [t["room"] for t in told] == ["hall"] * 7
    x, y, z = HALL.lamps[0].flame
    assert told[0]["flame"] == pytest.approx([x, y, -z])


@pytest.fixture(scope="module")
def godot(built_manifest):
    """What tools/godot_lamps.gd says: the lamps at noon and at night, and what sways."""
    if not GODOT.exists():
        pytest.skip("Godot isn't installed")
    script = ROOT / "tools" / "godot_lamps.gd"
    command = [GODOT, "--headless", "--fixed-fps", "30", "--path", ROOT / "godot"]
    command += ["--script", script, "--", "--assets", built_manifest.parent, "--mute"]
    run = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=180)
    said = [x.split(" ", 2)[1:] for x in run.stdout.splitlines() if x.startswith("PL ")]
    out = {
        key: json.loads(value)
        for key, value in said
        if key in ("lamps", "sways", "lampzones", "level")
    }
    assert len(out) == 4, run.stdout + run.stderr
    return out


def test_godot_lights_them_after_dark(godot):
    noon, night, *_ = godot["lamps"]
    assert len(noon) == len(night) == 16  # the hall's 7, the dome's 2, 1, and the baths' 6
    assert not any(lamp["on"] for lamp in noon)
    assert all(lamp["on"] and lamp["energy"] > 0 for lamp in night)
    hall = [lamp["at"][2] for lamp in night if abs(lamp["at"][0]) < 1]
    assert sorted(hall) == pytest.approx([-12, -8, -4, 0, 4, 8, 12])


def test_godot_burns_them_at_the_nights_level_and_the_player_turns_them(godot):
    """pl-co2: the level is the night's own (core/lamplight.py) until the player presses = or -."""
    _, night, up, out = godot["lamps"]
    level = godot["level"]
    assert LOW <= level <= HIGH
    designed = night[0]["energy"] / level
    assert up[0]["energy"] == pytest.approx(designed * (level + 3 * STEP), rel=1e-4)
    assert not any(lamp["on"] for lamp in out)


def test_godot_bounces_their_light_about_each_room_that_has_them(godot):
    zones = godot["lampzones"]
    baths = [z for z in zones if z[0] > 25]  # the cold and hot halls, east of the vestibule
    assert len(baths) == 2
    (vestibule, dome, hall) = sorted(
        (z for z in zones if z not in baths), key=lambda z: (z[0] < 10, z[2])
    )
    cx, cz = DOME.center
    h = DOME.half
    assert dome == pytest.approx([cx - h, cx + h, -cz - h, -cz + h])
    assert hall[0] < 0 < hall[1]
    assert vestibule[3] < -18  # north of the court


def test_only_plants_sway(godot):
    """Godot redraws a lamp's shadows every frame if anything near it might move."""
    assert godot["sways"]
    assert all(name.startswith(("tree", "bed")) for name in godot["sways"]), godot["sways"]
