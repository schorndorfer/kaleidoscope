"""The first resonance (pl-0z9.4, docs/superpowers/specs/2026-12-10-first-resonance-design.md):
a whole eight-pointed star of coloured light, from a window set at the drafting table, centred
on the back wall of the Glass Hall's niche, as its muqarnas is built on an eight-fold plan.

A measurement of light, never a match against stored answers: points on the niche's back wall
are traced towards the sun, through the east wall, into the glass picture (`hall-window`), and
asked which star of each window's sentence lights them. The renderers port this and are held
to it (tests/test_resonance.py). Which sentences, days and hours answer is nowhere here.
"""

from __future__ import annotations

import math
from functools import cache

import numpy as np
from shapely.geometry import Point, Polygon
from shapely.strtree import STRtree

from persian_light.core.layout import Layout, Vec3
from persian_light.core.sunlight import lit_through, sun_direction
from persian_light.core.tilings import TILINGS
from persian_light.persia.drafting import picture_x, window_strips
from persian_light.persia.glass import (
    REFERENCE_PX_PER_M,
    GlassDesign,
    pattern_origin,
    window_mask_and_frame,
)
from persian_light.persia.pattern import edge_for_radius, star_pattern
from persian_light.persia.sentences import parse_sentence
from persian_light.persia.windows import GLASS_HALL_PANEL as PANEL

# The niche's back wall: its middle, in plan (x east, z north); the target may be at any
# height between LOWEST and HIGHEST, wherever the season's light reaches.
NICHE_X, NICHE_Z = -8.5, 0.0
NICHE_RADIUS = 2.0  # its plan radius: the back wall is a half-cylinder round x = -6.5
NICHE_MOUTH_X = -6.5
HOOD_SPRING = 3.0
LOWEST, HIGHEST, HEIGHT_STEP = 0.6, 2.55, 0.15  # the ring stays below the hood's spring
CORE_RADIUS = 0.15  # the star's light must cover this circle (5 points) …
BODY_RADIUS = 0.24  # … and this one (8 points): its body, not only its heart …
RING_RADIUS = 0.45  # … and none of this ring (8 points) may be lit by the same star
CENTRE_TOLERANCE = 0.10  # the star's centre within this of the circle's, m (in the glass)
STAR_POINTS = 8  # as the muqarnas: eight-fold
SEEING_ELEVATION = 4.0  # the sun's height, degrees, below which nothing is seen by it
LATITUDE = 29.6  # Shiraz, as persia/world.py rounds it
ROOM = "hall"  # the room the niche opens from: the couplet is written only for one in it


def port_params() -> dict[str, float | str]:
    """The niche and the trigger's numbers, for the renderers' ports (exported with the
    hall-window asset): they trace in their own frame (z south) and name no place."""
    return {
        "room": ROOM,
        "back_x": NICHE_X,
        "z": NICHE_Z,
        "radius": NICHE_RADIUS,
        "mouth_x": NICHE_MOUTH_X,
        "hood_spring": HOOD_SPRING,
        "lowest": LOWEST,
        "highest": HIGHEST,
        "height_step": HEIGHT_STEP,
        "core_radius": CORE_RADIUS,
        "body_radius": BODY_RADIUS,
        "ring_radius": RING_RADIUS,
        "centre_tolerance": CENTRE_TOLERANCE,
        "star_points": STAR_POINTS,
        "seeing_elevation": SEEING_ELEVATION,
    }


def _on_wall(s: float, y: float) -> Vec3:
    """The point `s` metres round the back wall from its middle (+ north), at height `y`."""
    phi = s / NICHE_RADIUS
    return (NICHE_MOUTH_X - NICHE_RADIUS * math.cos(phi), y, NICHE_Z + NICHE_RADIUS * math.sin(phi))


def niche_points(height: float) -> tuple[list[Vec3], list[Vec3]]:
    """The core (the middle, four round it and eight round its body) and the ring of points on
    the back wall."""
    core = [_on_wall(0.0, height)] + [
        _on_wall(CORE_RADIUS * math.cos(a), height + CORE_RADIUS * math.sin(a))
        for a in np.arange(4) * math.pi / 2
    ]
    core += [
        _on_wall(BODY_RADIUS * math.cos(a), height + BODY_RADIUS * math.sin(a))
        for a in np.arange(8) * math.pi / 4
    ]
    ring = [
        _on_wall(RING_RADIUS * math.cos(a), height + RING_RADIUS * math.sin(a))
        for a in np.arange(8) * math.pi / 4
    ]
    return core, ring


_HALLS: dict[int, tuple] = {}  # by the layout's identity (a layout isn't hashable)


def _hall(layout: Layout):
    """The east wall's plane, the hall's columns and the buildings round the court."""
    if id(layout) not in _HALLS:
        hall = layout.room(ROOM)
        (east,) = (
            w for w, os in hall.openings.items() if any(o.id == "hall-east-glass" for o in os)
        )
        columns = tuple(c for c in layout.all_columns() if hall.polygon.contains(Point(c.center)))
        _HALLS[id(layout)] = (hall.wall_plane(east), columns, tuple(layout.massing()), layout)
    return _HALLS[id(layout)][:3]


@cache
def _glass() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Alpha of the mask, the frame, and the frame with open heads (glass.py)."""
    return tuple(np.asarray(im)[..., 3] for im in window_mask_and_frame(PANEL))  # type: ignore[return-value]


_STRIPS: dict[int, list[tuple[float, float]]] = {}


def _strips(layout: Layout) -> list[tuple[float, float]]:
    """Each window's strip of the glass picture, (u0, u1) in pixels, north to south, as the
    table sets them (drafting.window_strips)."""
    if id(layout) not in _STRIPS:
        W = PANEL.size_px[0]
        _STRIPS[id(layout)] = [(s["u0"] * W, s["u1"] * W) for s in window_strips(layout)]
    return _STRIPS[id(layout)]


def through_glass(
    layout: Layout, sun: Vec3, point: Vec3, open_heads: frozenset[int]
) -> tuple[int, float, float] | None:
    """The strip (0 the northernmost) and the glass picture's pixel (u, v) the sun reaches
    `point` through, past the hall's columns and the buildings round the court; None if it
    comes through no glass: the door, the wall, the wood. `open_heads`: the strips whose arch
    heads show their pattern (set at the table), not the orosi's sunburst."""
    plane, columns, massing = _hall(layout)
    p, s = np.asarray(point, float), np.asarray(sun, float)
    if s[0] <= 0 or math.degrees(math.asin(s[1])) <= SEEING_ELEVATION:  # west, or not yet up
        return None
    mouth = p + (NICHE_MOUTH_X - p[0]) / s[0] * s  # in through the niche's mouth, under its hood
    if abs(mouth[2] - NICHE_Z) > NICHE_RADIUS * 0.98 or mouth[1] > HOOD_SPRING:
        return None
    n, o = np.asarray(plane.normal, float), np.asarray(plane.origin, float)
    if s @ n >= -0.02:
        return None
    x, y = plane.to_wall(tuple(p + ((o - p) @ n) / (s @ n) * s))
    # The picture reads as authored from inside: mirrored along the plan's wall.
    u, v = (picture_x(x) - PANEL.x0) * PANEL.px_per_m, (PANEL.y1 - y) * PANEL.px_per_m
    W, H = PANEL.size_px
    if not (0 <= u < W and 0 <= v < H):
        return None
    strip = next((k for k, (u0, u1) in enumerate(_strips(layout)) if u0 <= u < u1), None)
    if strip is None:
        return None
    arch = min(
        (w for i, w in enumerate(PANEL.windows) if i not in PANEL.doors),
        key=lambda w: abs(w.center_x - x),
    )
    outline = [tuple(map(float, q)) for q in arch.outline()]
    if not lit_through(tuple(p), tuple(s), plane, outline, columns, massing):
        return None
    mask, frame, head = _glass()
    wood = head if strip in open_heads else frame
    if mask[int(v), int(u)] == 0 or wood[int(v), int(u)] > 0:
        return None
    return strip, float(u), float(v)


@cache
def _stars(tiling: str, angle: float, scale: float):
    """The pattern's star polygons, in the glass picture's pixels, inside their lead; with
    their centres and numbers of points."""
    W, H = PANEL.size_px
    k = PANEL.px_per_m / REFERENCE_PX_PER_M
    edge = edge_for_radius(tiling, GlassDesign("", 0, "").star_radius_px * k * scale)
    cells = star_pattern(tiling, angle, (0, 0, W, H), edge=edge, origin=pattern_origin(PANEL))
    polygons = [Polygon(c.star.outline).buffer(-0.04 * edge) for c in cells]
    centres = [tuple(map(float, c.tile.center)) for c in cells]
    points = [len(c.tile.vertices) for c in cells]
    return STRtree(polygons), polygons, centres, points


def star_at(said: str, px: tuple[float, float]) -> tuple[int, int] | None:
    """Which star of `said`'s pattern holds the glass pixel `px`, and its number of points
    (a rosette at its heart counts as the star's, a jewel in it); None in a tile's ground
    or the lead."""
    _, tiling, angle, _, scale = parse_sentence(said)
    if tiling not in TILINGS:  # girih, Penrose, the Darb-i Imam: strapwork, no Hankin's stars
        return None
    tree, polygons, _, points = _stars(tiling, angle, scale)
    q = Point(px)
    for j in tree.query(q):
        if polygons[j].contains(q):
            return int(j), points[j]
    return None


def _whole_star(
    core: list[tuple[int, int] | None], ring: list[tuple[int, int] | None], off: float
) -> bool:
    """One eight-pointed star lights the whole core, none of the ring, and is centred."""
    first = core[0]
    if first is None or first[1] != STAR_POINTS or any(c != first for c in core):
        return False
    return all(r != first for r in ring) and off <= CENTRE_TOLERANCE


def niche_answers(layout: Layout, record: list[str], day: float, hour: float) -> bool:
    """Does the niche answer the windows `record` sets, at this solar hour of this day?"""
    return niche_answer(layout, record, day, hour) is not None


def niche_answer(layout: Layout, record: list[str], day: float, hour: float) -> str | None:
    """The sentence whose star answers in the niche, at this solar hour of this day; None if
    none does."""
    if not record:
        return None
    sun = sun_direction(hour, int(day), LATITUDE)
    said: dict[int, str] = {}
    for s in record:  # oldest first: "east" sets them all, a window's own sentence after wins
        window = parse_sentence(s)[0]
        for k in range(len(_strips(layout))) if window is None else (window,):
            said[k] = s
    heads = frozenset(said)
    for y in np.arange(LOWEST, HIGHEST + 1e-9, HEIGHT_STEP):
        core, ring = niche_points(float(y))
        traced = [through_glass(layout, sun, p, heads) for p in core]
        if any(t is None for t in traced) or len({t[0] for t in traced}) != 1:
            continue
        strip = traced[0][0]
        if strip not in said:
            continue
        sentence = said[strip]
        hits = [star_at(sentence, (t[1], t[2])) for t in traced]
        ring_hits = []
        for p in ring:
            t = through_glass(layout, sun, p, heads)
            ring_hits.append(
                None if t is None or t[0] != strip else star_at(sentence, (t[1], t[2]))
            )
        if hits[0] is None:
            continue
        _, tiling, angle, _, scale = parse_sentence(sentence)
        centre = _stars(tiling, angle, scale)[2][hits[0][0]]
        off = math.dist(centre, (traced[0][1], traced[0][2])) / PANEL.px_per_m
        if _whole_star(hits, ring_hits, off):
            return sentence
    return None


class NicheWatch:
    """Run every few seconds of sky time: True when the niche answers, once a day for each
    window's sentence that answers ("the same windows the same morning", the spec, is the
    window whose star is in the niche: setting others while it stays doesn't answer again)."""

    def __init__(self, layout: Layout | None) -> None:
        self.layout = layout
        self._answered: set[tuple[str, int]] = set()

    def step(self, record: list[str], day: float, hour: float) -> bool:
        said = niche_answer(self.layout, record, day, hour)
        if said is None or (said, int(day)) in self._answered:
            return False
        self._answered = {k for k in self._answered if k[1] == int(day)} | {(said, int(day))}
        return True
