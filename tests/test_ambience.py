"""Ambient sound: sources placed from the architecture, the floor's footsteps, and the
synthesized sounds (core/ambience.py, pl-tv7.1)."""

import numpy as np
import pytest

from persian_light.core.ambience import (
    LOOP_SECONDS,
    SR,
    STEP_SECONDS,
    STEP_VARIANTS,
    ambient_sources,
    sounds,
    with_ambience,
)
from persian_light.persia.nasir_al_mulk import nasir_al_mulk


@pytest.fixture(scope="module")
def layout():
    return nasir_al_mulk(("glass",))


@pytest.fixture(scope="module")
def all_sounds():
    return sounds()


def test_sources_follow_the_architecture(layout):
    by_kind = {}
    for s in ambient_sources(layout):
        by_kind.setdefault(s.kind, []).append(s)
    # The court's pool splashes (it's open to the sky); the hammam's three pools lap (the
    # cold hall's, the hot hall's and its channel).
    assert len(by_kind["fountain"]) == 1 and len(by_kind["lapping"]) == 3
    assert len(by_kind["birds"]) == len(layout.beds)
    # Wind at every open door of the court, at the door itself.
    court = layout.room("court")
    doors = [o for os in court.openings.values() for o in os if o.kind == "door" and not o.shut]
    assert len(by_kind["wind"]) == len(doors) >= 1
    for w in by_kind["wind"]:
        assert court.polygon.exterior.distance(_point(w.position)) < 0.05
    # Every source sits at a sensible height over its floor.
    for s in ambient_sources(layout):
        assert layout.floor_at(s.position[0], s.position[2]) - 0.5 < s.position[1]


def _point(p):
    from shapely.geometry import Point

    return Point(p[0], p[2])


def test_ambience_keeps_the_layouts_own_sources(layout):
    full = with_ambience(layout)
    assert full.sounds[: len(layout.sounds)] == layout.sounds
    assert len(full.sounds) == len(layout.sounds) + len(ambient_sources(layout))


def test_footsteps_by_floor(layout):
    steps = {r.id: layout.footsteps(r.id) for r in layout.rooms}
    assert steps["hammam"] == "wet"  # roofed, with pools: a bath
    assert steps["court"] == "stone"  # a pool, but open to the sky: dry paving
    assert steps["hall"] == "stone"
    assert {r["id"]: r["footsteps"] for r in layout.to_json()["rooms"]} == steps


def test_loops_are_seamless_and_steps_have_their_variants(all_sounds):
    for kind, seconds in LOOP_SECONDS.items():
        x = all_sounds[kind]
        assert len(x) == pytest.approx((seconds - 1.0) * SR, abs=2)  # the crossfade folds in
        assert np.abs(x).max() == pytest.approx(0.9, abs=1e-6)
        # Round the loop, the join is no bigger a jump than the sound makes anyway.
        typical = np.percentile(np.abs(np.diff(x)), 99)
        assert abs(x[-1] - x[0]) <= typical
    for surface in ("stone", "carpet", "wet"):
        x = all_sounds[f"steps-{surface}"]
        n = int(STEP_SECONDS * SR)
        assert len(x) == STEP_VARIANTS * n
        slots = x.reshape(STEP_VARIANTS, n)
        assert all(np.abs(s).max() > 0.2 for s in slots)  # every variant is a step
        assert not np.allclose(slots[0], slots[1])  # and they differ


def test_sounds_have_their_character(all_sounds):
    def centroid(x):
        f = np.fft.rfftfreq(len(x), 1 / SR)
        p = np.abs(np.fft.rfft(x)) ** 2
        return (f * p).sum() / p.sum()

    c = {k: centroid(v) for k, v in all_sounds.items()}
    assert c["fountain"] > 2000 and c["birds"] > 2000  # bright
    assert c["wind"] < 800 and c["lapping"] < 1000  # low
    assert c["steps-carpet"] < c["steps-stone"] < c["steps-wet"]  # muffled < hard < splashy


def test_the_same_every_build(all_sounds):
    again = sounds()
    assert all(np.array_equal(all_sounds[k], again[k]) for k in all_sounds)


def test_a_plop_is_short_bright_then_rings_and_dies_away():
    """A pebble into water (pl-s92.4): several variants, each under half a second, loudest at
    once (the splash), the bubble's ring in the hundreds of hertz, silent at the end."""
    from persian_light.core.ambience import PLOP_VARIANTS, SR, sounds

    s = sounds()
    plops = [s[f"plop-{k + 1}"] for k in range(PLOP_VARIANTS)]
    assert PLOP_VARIANTS >= 3 and not np.allclose(plops[0], plops[1])
    for p in plops:
        assert len(p) / SR <= 0.5
        env = np.abs(p)
        assert env[: int(0.03 * SR)].max() == pytest.approx(0.9)  # the splash, at once
        assert env[-int(0.01 * SR) :].max() < 0.01  # no click at the end
        ring = p[int(0.03 * SR) : int(0.15 * SR)]
        f = np.fft.rfftfreq(len(ring), 1 / SR)[np.argmax(np.abs(np.fft.rfft(ring)))]
        assert 300 < f < 2000
