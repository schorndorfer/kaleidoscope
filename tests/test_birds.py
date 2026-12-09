import numpy as np
import pytest

from persian_light.core.space_gltf import space_scene
from persian_light.persia.birds import FLOCK, PERIOD, SPECIES, bird_mesh, wing_mesh
from persian_light.persia.courtyard import COURT_HEIGHT, COURT_X0, COURT_X1, courtyard


def test_every_bird_has_a_looped_round_inside_the_court():
    layout = courtyard()
    assert len(layout.birds) == len(FLOCK)
    for b in layout.birds:
        assert b.stops[0].arrive == 0 and b.period == PERIOD
        assert len(b.stops) >= 5  # it gets about
        for s, nxt in zip(b.stops, b.stops[1:], strict=False):
            assert s.arrive <= s.leave < nxt.arrive  # sits, then flies, in order
        assert b.stops[-1].leave < PERIOD  # and flies home before the loop restarts
        for s in b.stops:
            x, y, z = s.at
            assert COURT_X0 < x < COURT_X1 and -18 < z < 18 and 0 <= y < COURT_HEIGHT


def test_birds_keep_to_their_kinds_perches():
    """Doves feed on the ground; bulbuls sit up in the trees and on the hedges."""
    layout = courtyard()
    for b in layout.birds:
        heights = [s.at[1] for s in b.stops]
        if b.species == "dove":
            assert max(heights) < 0.3
        if b.species == "bulbul":
            assert min(heights) > 0.4


def test_flights_are_a_birds_pace():
    layout = courtyard()
    speed = {sp.name: sp.speed for sp in SPECIES}
    for b in layout.birds:
        stops = [*b.stops, b.stops[0]]
        for k, s in enumerate(b.stops):
            arrive = stops[k + 1].arrive if k + 1 < len(b.stops) else b.period
            d = np.linalg.norm(np.subtract(stops[k + 1].at, s.at))
            assert d / (arrive - s.leave) <= speed[b.species] + 1e-6


@pytest.mark.parametrize("sp", SPECIES)
def test_a_bird_is_small_stands_on_its_feet_and_has_a_wing(sp):
    body, wing = bird_mesh(sp), wing_mesh(sp)
    lo, hi = body.vertices.min(0), body.vertices.max(0)
    assert lo[2] == pytest.approx(-sp.stand, abs=0.002 * sp.scale)  # feet at -stand
    assert 0.12 < (hi[0] - lo[0]) / sp.scale < 0.2  # a sparrow's length, scaled
    assert len(body.faces) < 600 and len(wing.faces) < 20
    assert (wing.vertices[:, 1] >= 0).all()  # spread to one side, to be mirrored
    assert (body.colors[:, 3] == 255).all()  # no sway: the renderers move it whole


def test_birds_ride_in_the_layout_json_and_the_glb():
    layout = courtyard()
    data = layout.to_json()
    assert len(data["birds"]) == len(layout.birds)
    assert len(data["birds"][0]["stops"][0]) == 5  # x, y, z, arrive, leave
    meshes = {sp.body_asset: bird_mesh(sp) for sp in SPECIES}
    meshes |= {sp.wing_asset: wing_mesh(sp) for sp in SPECIES}
    scene = space_scene(layout, meshes, {})
    names = set(scene.graph.nodes_geometry)
    for i in range(len(layout.birds)):
        assert {f"bird-{i}-body", f"bird-{i}-wing-r", f"bird-{i}-wing-l"} <= names
