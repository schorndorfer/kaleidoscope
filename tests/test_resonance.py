"""The first resonance's light test (pl-0z9.4): a whole eight-pointed star of light, from a
window set at the drafting table, centred in the Glass Hall's niche. These prove what doesn't
answer; that something does is the studio's sealed test."""

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from persian_light.core.sunlight import lit_through, sun_direction
from persian_light.persia import build, resonance, sentences
from persian_light.persia.glass import pattern_origin
from persian_light.persia.windows import GLASS_HALL_PANEL as P

LAT = 29.6
GODOT = shutil.which("godot") or "/Applications/Godot.app/Contents/MacOS/Godot"


@pytest.fixture(scope="module")
def layout():
    return build._layout()


def test_nothing_answers_at_night_or_with_nothing_set(layout):
    every = ["east:4.8.8:62:Shiraz:0.5"]
    assert not resonance.niche_answers(layout, every, 172, 2.0)
    assert not resonance.niche_answers(layout, every, 172, 21.0)
    for day in range(1, 366, 15):
        for hour in (6.0, 6.5, 7.0, 7.5):
            assert not resonance.niche_answers(layout, [], day, hour)


def test_a_six_pointed_star_never_answers(layout):
    every = [
        f"east-{k}:6.6.6:30:Kashan:{s}"
        for k, s in zip(range(1, 7), (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), strict=True)
    ]
    for day in range(20, 330, 4):
        for hour in [5.8 + m / 20 for m in range(40)]:
            assert not resonance.niche_answers(layout, every, day, hour)


def test_light_through_the_door_isnt_glass(layout):
    """The middle arch, opposite the niche, is the open door: its light is plain."""
    sun = sun_direction(6.6, 80, LAT)
    point = (resonance.NICHE_X, 1.5, resonance.NICHE_Z)
    hall = layout.room("hall")
    door = [tuple(map(float, q)) for q in P.windows[P.doors[0]].outline()]
    (east,) = (w for w, os in hall.openings.items() if any(o.id == "hall-east-glass" for o in os))
    assert lit_through(point, sun, hall.wall_plane(east), door)
    assert resonance.through_glass(layout, sun, point, frozenset(range(6))) is None


def test_the_sash_cant_reach_the_niche_but_an_open_head_can(layout):
    """Task 1's finding, kept: light reaching the niche comes through the arch heads."""
    reached = {False: 0, True: 0}
    for day in range(20, 330, 3):
        for hour in [5.8 + m / 30 for m in range(60)]:
            sun = sun_direction(hour, day, LAT)
            for y in (1.0, 1.5, 2.0):
                p = (resonance.NICHE_X, y, resonance.NICHE_Z)
                for heads in (False, True):
                    if resonance.through_glass(
                        layout, sun, p, frozenset(range(6)) if heads else frozenset()
                    ):
                        reached[heads] += 1
    assert reached[False] == 0 and reached[True] > 50


def test_star_at_finds_the_star_and_its_points():
    from persian_light.persia.glass import REFERENCE_PX_PER_M, GlassDesign
    from persian_light.persia.pattern import edge_for_radius, star_pattern

    W, H = P.size_px
    edge = edge_for_radius(
        "4.8.8", GlassDesign("", 0, "").star_radius_px * P.px_per_m / REFERENCE_PX_PER_M * 0.5
    )
    cells = star_pattern("4.8.8", 62, (0, 0, W, H), edge=edge, origin=pattern_origin(P))
    octagon = next(
        c for c in cells if len(c.tile.vertices) == 8 and 1000 < c.tile.center[0] < W - 1000
    )
    square = next(
        c for c in cells if len(c.tile.vertices) == 4 and 1000 < c.tile.center[0] < W - 1000
    )
    said = "east-3:4.8.8:62:Shiraz:0.5"
    hit = resonance.star_at(said, tuple(octagon.tile.center))
    assert hit is not None and hit[1] == 8
    assert resonance.star_at(said, tuple(square.tile.center))[1] == 4
    corner = tuple(octagon.tile.vertices[0])
    assert resonance.star_at(said, corner) is None  # a tile's corner: ground glass, not a star


def test_a_whole_centred_eight_pointed_star_and_nothing_less():
    on = (4, 8)
    ring = [(1, 8), None, (2, 4), None, (3, 8), None, (5, 4), None]
    assert resonance._whole_star([on] * 5, ring, 0.05)
    assert not resonance._whole_star(
        [on] * 5, ring, resonance.CENTRE_TOLERANCE + 0.05
    )  # off centre
    assert not resonance._whole_star([on] * 5, [on, *ring[1:]], 0.05)  # spills past the ring
    assert not resonance._whole_star([on] * 4 + [None], ring, 0.05)  # cut by the frame
    assert not resonance._whole_star([(4, 6)] * 5, ring, 0.05)  # six-pointed
    assert not resonance._whole_star([on] * 4 + [(7, 8)], ring, 0.05)  # two stars


def test_the_whole_star_sits_below_the_hood():
    """The ring is tested on the back wall, under the hood: a ring point above the hood's
    spring sees no glass and can't tell a whole star from one the hood cuts."""
    assert resonance.HIGHEST + resonance.RING_RADIUS <= resonance.HOOD_SPRING + 1e-9


def test_the_star_must_light_its_body_not_only_its_heart():
    """Eight points round a circle of BODY_RADIUS join the core: a star cut by the edge of the
    light through an arch head doesn't answer for its lit heart alone."""
    y = 1.5
    core, _ = resonance.niche_points(y)
    r = resonance.BODY_RADIUS
    body = [
        resonance._on_wall(r * math.cos(a), y + r * math.sin(a))
        for a in [k * math.pi / 4 for k in range(8)]
    ]
    assert [c for p in core[5:] for c in p] == pytest.approx([c for p in body for c in p])
    assert resonance.CORE_RADIUS < resonance.BODY_RADIUS < resonance.RING_RADIUS


def test_the_watch_answers_once_a_day(monkeypatch):
    calls = []
    monkeypatch.setattr(
        resonance,
        "niche_answer",
        lambda layout, record, day, hour: calls.append(1) or record[-1],
    )
    watch = resonance.NicheWatch(None)
    record = ["east-3:4.8.8:62:Shiraz:0.5"]
    assert watch.step(record, 120.0, 6.0)
    assert not any(watch.step(record, 120.0, 6.0 + m / 60) for m in range(1, 31))
    assert watch.step(record, 121.0, 6.0)
    assert not watch.step(record, 121.0, 6.1)


def test_the_watch_answers_once_a_day_for_the_window_that_answers(monkeypatch):
    """ "The same windows the same morning" (the spec): the window whose star is in the niche.
    Setting another window, while that star stays, doesn't answer again; nor does going back
    to a window that already answered today. A different window answering does."""
    a = "east-5:4.8.8:30:Shiraz:0.9"
    b = "east-4:4.8.8:40:Shiraz"
    other = "east-2:6.6.6:30:Kashan"
    monkeypatch.setattr(
        resonance,
        "niche_answer",
        lambda layout, record, day, hour: next((s for s in record if s != other), None),
    )
    watch = resonance.NicheWatch(None)
    assert watch.step([a], 120.0, 6.0)
    assert not watch.step([a, other], 120.0, 6.1)  # another window set: the same star
    assert watch.step([b], 120.0, 6.2)  # a different window answering
    assert not watch.step([a], 120.0, 6.3)  # back to the first: it answered today
    assert watch.step([a], 121.0, 6.0)  # tomorrow


def test_niche_answer_names_the_sentence_and_niche_answers_agrees(layout):
    every = ["east:4.8.8:62:Shiraz:0.5"]
    assert resonance.niche_answer(layout, every, 172, 2.0) is None
    assert resonance.niche_answer(layout, [], 172, 9.0) is None


@pytest.mark.parametrize("tiling", ["girih", "penrose", "darb-i-imam"])
def test_strapwork_patterns_hold_no_star_for_the_niche(tiling):
    """Girih, Penrose and the Darb-i Imam are strapwork, not Hankin's stars: none is the
    niche's eight-pointed star, and a window set with one mustn't break the watch."""
    assert resonance.star_at(f"east-3:{tiling}:60:Shiraz", (2800.0, 500.0)) is None


# The ports (pl-0z9.4 Task 6): each renderer traces the same light as the core. The moments are
# found by sweeping here, not named, so no answer's hour is written down in this repository.
EVERY = "east:4.8.8:62:Shiraz:0.5"
SIX = "east:6.6.6:30:Kashan:0.7"


@pytest.fixture(scope="module")
def port_cases(layout):
    heads = frozenset(range(6))
    by_strip: dict[int, list[tuple[int, float]]] = {}
    for day in range(16, 330, 5):
        for m in range(0, 150, 3):
            hour = 5.5 + m / 60
            sun = sun_direction(hour, day, LAT)
            for y in (1.0, 1.8, 2.5):
                t = resonance.through_glass(
                    layout, sun, (resonance.NICHE_X, y, resonance.NICHE_Z), heads
                )
                found = by_strip.setdefault(t[0], []) if t is not None else []
                if t is not None and len(found) < 3 and (day, hour) not in found:
                    found.append((day, hour))
    moments = [*(m for found in by_strip.values() for m in found), (172, 9.0)]
    cases, expected = [], []
    for day, hour in moments:
        sun = sun_direction(hour, day, LAT)
        for y in [0.6 + 0.3 * i for i in range(8)]:
            for s in (-0.6, -0.3, 0.0, 0.3, 0.6):
                p = resonance._on_wall(s, y)
                cases.append([day, hour, [p[0], p[1], -p[2]]])  # the renderers' frame: z south
                t = resonance.through_glass(layout, sun, p, heads)
                if t is None:
                    expected.append(None)
                    continue
                hit = resonance.star_at(EVERY, (t[1], t[2]))
                centre = None
                if hit is not None:
                    _, tiling, angle, _, scale = sentences.parse_sentence(EVERY)
                    centre = list(resonance._stars(tiling, angle, scale)[2][hit[0]])
                expected.append([t[0], t[1], t[2], centre, hit and hit[1]])
    answers = [[[EVERY], 172, 2.0], [[EVERY], 172, 21.0], [[], *moments[0]]]
    answers += [[[SIX], day, hour] for day, hour in moments]
    return {"latitude": LAT, "record": [EVERY], "cases": cases, "answers": answers}, expected


def _agrees(got, expected):
    assert sum(e is not None for e in expected) >= 20, "too few traced points to compare"
    assert sum(e is not None and e[3] is not None for e in expected) >= 10, "too few on a star"
    assert len(got["traced"]) == len(expected)
    for i, (g, e) in enumerate(zip(got["traced"], expected, strict=True)):
        if e is None or g is None:
            assert g == e, f"case {i}: port {g}, core {e}"
            continue
        assert g[0] == e[0], f"case {i}: strip {g[0]} != {e[0]}"
        assert abs(g[1] - e[1]) <= 1 and abs(g[2] - e[2]) <= 1, (
            f"case {i}: pixel {g[1:3]} != {e[1:3]}"
        )
        assert g[4] == e[4], f"case {i}: star's points {g[4]} != {e[4]}"
        if e[3] is not None:
            assert math.dist(g[3], e[3]) <= 1, f"case {i}: star centre {g[3]} != {e[3]}"
    assert got["answers"] == [False] * len(got["answers"])


def test_the_web_viewer_traces_the_same(port_cases, built_manifest):
    if not (Path(__file__).parents[1] / "web" / "node_modules").is_dir():
        pytest.skip("the web viewer isn't installed (cd web && npm install)")
    cases, expected = port_cases
    cases = {**cases, "assets": str(built_manifest.parent)}
    out = subprocess.run(
        ["node", "tools/web_resonance.mjs", json.dumps(cases)],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
    )
    _agrees(json.loads(out.stdout.strip().splitlines()[-1]), expected)


def test_godot_traces_the_same(port_cases, built_manifest, tmp_path):
    if not Path(GODOT).exists():
        pytest.skip("Godot isn't installed")
    cases, expected = port_cases
    (tmp_path / "cases.json").write_text(json.dumps(cases))
    out = subprocess.run(
        [
            GODOT,
            "--headless",
            "--path",
            "godot",
            "--script",
            "../tools/godot_resonance.gd",
            "--",
            str(tmp_path / "cases.json"),
            "--assets",
            str(built_manifest.parent),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    line = next((x for x in out.stdout.splitlines() if x.startswith("PL resonance ")), None)
    assert line, out.stdout[-2000:] + out.stderr[-2000:]
    _agrees(json.loads(line.removeprefix("PL resonance ")), expected)


def test_the_ports_are_told_the_niches_room(layout):
    """Out of it, the moment is the light and a far setar, never the couplet (owner, 11 Dec
    2026): the ports learn which room the niche opens from, as they name no place."""
    from shapely.geometry import Point

    room = layout.room(resonance.port_params()["room"])
    assert room.polygon.contains(Point(resonance.NICHE_MOUTH_X + 0.5, resonance.NICHE_Z))


def test_the_niche_is_given_to_the_ports(built_manifest):
    """The renderers name no place: they read the niche and the trigger's numbers from the
    hall-window asset, which carries the core's own."""
    manifest = json.loads(built_manifest.read_text())
    (window,) = (a for a in manifest["assets"] if a["id"] == "hall-window")
    assert window["params"]["niche"] == resonance.port_params()
    assert window["params"]["niche"]["star_points"] == 8


def test_the_niche_has_its_setar_phrase(built_manifest):
    """The moment's sound, built for the renderers: a setar phrase in Shur from the niche, from
    persia/dastgah.py's instruments."""
    import wave

    manifest = json.loads(built_manifest.read_text())
    (setar,) = (a for a in manifest["assets"] if a["id"] == "music-setar-shur-niche")
    assert setar["params"] == {"instrument": "setar", "mode": "shur", "tonic": "G", "for": "niche"}
    with wave.open(str(built_manifest.parent / setar["path"])) as w:
        assert 6 <= w.getnframes() / w.getframerate() <= 12


def test_the_couplet_is_set_in_the_books_font():
    """The web viewer writes the couplet in the Noto Nastaliq the Book uses in Godot: the same
    file, with its licence."""
    root = Path(__file__).parents[1]
    for name in ("NotoNastaliqUrdu-Regular.ttf", "OFL.txt"):
        assert (root / "web/public/fonts" / name).read_bytes() == (
            root / "godot/fonts" / name
        ).read_bytes()
