"""The Glass Hall's lamps by night (pl-7n6): where they hang, their mesh, and Godot's light."""

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from persian_light.core.frame import to_engine
from persian_light.persia import lamps
from persian_light.persia.glass_hall import HALL_BAYS, glass_hall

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
    out = {key: json.loads(value) for key, value in said if key in ("lamps", "sways")}
    assert len(out) == 2, run.stdout + run.stderr
    return out


def test_godot_lights_them_after_dark(godot):
    noon, night = godot["lamps"]
    assert len(noon) == len(night) == 7
    assert not any(lamp["on"] for lamp in noon)
    assert all(lamp["on"] and lamp["energy"] > 0 for lamp in night)
    assert sorted(lamp["at"][2] for lamp in night) == pytest.approx([-12, -8, -4, 0, 4, 8, 12])


def test_only_plants_sway(godot):
    """Godot redraws a lamp's shadows every frame if anything near it might move."""
    assert godot["sways"]
    assert all(name.startswith(("tree", "bed")) for name in godot["sways"]), godot["sways"]
