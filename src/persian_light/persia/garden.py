"""Garden planting as textures: what a bed of a Persian garden looks like from a path.

A low clipped hedge runs inside the kerb; within it, ground cover in mottled greens with
roses dotted through it (Shiraz is a city of roses). The mottling is smooth value noise,
seeded, so a design always comes out the same.

Bed coordinates are metres with the origin at a corner, x across the width and y along
the length; the image has x to the right and y down.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from persian_light.core.mesh import Mesh
from persian_light.persia.palettes import hex_to_rgb
from persian_light.persia.trees import _ball, _leaves, _rgba, _unit, with_sway


@dataclass(frozen=True)
class BedDesign:
    width: float  # metres
    length: float
    px_per_m: int = 64
    hedge: float = 0.35  # the clipped hedge just inside the kerb, metres
    roses: float = 0.9  # rose bushes per square metre
    seed: int = 3

    @property
    def size_px(self) -> tuple[int, int]:
        return round(self.width * self.px_per_m), round(self.length * self.px_per_m)


GROUND = ("#2e4a22", "#5a7a34")  # dark and light ground cover
HEDGE = ("#1f3a1c", "#33532a")
ROSES = ("#b8283c", "#e07a8a", "#f2e6e0")  # crimson, pink, white


def value_noise(shape: tuple[int, int], cell: float, rng: np.random.Generator) -> np.ndarray:
    """Smooth noise in 0…1: random values on a grid ``cell`` pixels apart, interpolated."""
    h, w = shape
    gh, gw = int(h / cell) + 2, int(w / cell) + 2
    grid = Image.fromarray((rng.random((gh, gw)) * 255).astype(np.uint8))
    big = grid.resize((round(gw * cell), round(gh * cell)), Image.Resampling.BICUBIC)
    return np.asarray(big, dtype=np.float64)[:h, :w] / 255


def render_bed(design: BedDesign) -> Image.Image:
    w, h = design.size_px
    rng = np.random.default_rng(design.seed)
    px = design.px_per_m
    # Two scales of mottling: clumps of plants, and leaves.
    n = 0.65 * value_noise((h, w), 0.6 * px, rng) + 0.35 * value_noise((h, w), 0.12 * px, rng)
    dark, light = (np.array(hex_to_rgb(c), dtype=np.float64) for c in GROUND)
    img = dark + (light - dark) * n[..., None]

    # The hedge: a band inside the edge, darker and finer-grained.
    ys, xs = np.mgrid[0:h, 0:w] / px
    edge = np.minimum.reduce([xs, ys, design.width - xs, design.length - ys])
    hedge = edge < design.hedge
    hd, hl = (np.array(hex_to_rgb(c), dtype=np.float64) for c in HEDGE)
    fine = value_noise((h, w), 0.08 * px, rng)
    img[hedge] = (hd + (hl - hd) * fine[..., None])[hedge]

    # Roses: small round bushes, each a cluster of blooms, inside the hedge.
    area = (design.width - 2 * design.hedge) * (design.length - 2 * design.hedge)
    colours = [np.array(hex_to_rgb(c), dtype=np.float64) for c in ROSES]
    for _ in range(round(area * design.roses)):
        cx = rng.uniform(design.hedge + 0.25, design.width - design.hedge - 0.25)
        cy = rng.uniform(design.hedge + 0.25, design.length - design.hedge - 0.25)
        colour = colours[rng.choice(len(colours), p=(0.5, 0.35, 0.15))]
        for _ in range(9):
            bx, by = cx + rng.normal(0, 0.09), cy + rng.normal(0, 0.09)
            r = rng.uniform(0.025, 0.045)
            near = (xs - bx) ** 2 + (ys - by) ** 2 < r * r
            img[near] = colour * rng.uniform(0.85, 1.05)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


# --------------------------------------------------------------------------- the planting in 3D

PLANTING_ASSET = "garden-bed-planting"
IRIS = ("#4b3a8c", "#6c5bb5", "#e8c84a")  # violet falls, lighter standards, the yellow beard
TULIP = ("#c42a2a", "#e0632a")  # red, flame
STEM = "#4a6b2e"


@dataclass(frozen=True)
class Planting:
    """What grows in a bed, in 3D (metres): a clipped box hedge just inside the kerb, rose
    bushes in two rows either side of the trees, and irises and tulips along the hedge."""

    width: float
    length: float
    kerb: float = 0.15  # the kerb's width, inside the bed's outline: planting starts within it
    hedge_width: float = 0.35
    hedge_height: float = 0.42
    rose_rows: float = 1.45  # each row's distance from the bed's long axis
    rose_spacing: float = 0.95
    clear_of: tuple[tuple[float, float], ...] = ()  # trees' trunks (bed coords), kept clear
    seed: int = 5


def planting_mesh(p: Planting) -> Mesh:
    """The bed's planting, centred on the origin (plan coordinates: x across the bed, y along
    it, z up from the planting's ground)."""
    rng = np.random.default_rng(p.seed)
    verts: list[np.ndarray] = []
    faces: list[np.ndarray] = []
    colors: list[np.ndarray] = []
    parts: list[str] = []

    def add(v: np.ndarray, f: np.ndarray, c: np.ndarray, part: str) -> None:
        faces.append(f + sum(len(x) for x in verts))
        verts.append(v)
        colors.append(c)
        parts.extend([part] * len(f))

    _hedge(p, rng, add)
    _roses(p, rng, add)
    _border_flowers(p, rng, add)
    mesh = Mesh(np.concatenate(verts), np.concatenate(faces), np.concatenate(colors), parts)
    # Sway: flowers and their stems from the foot up (tips most), the roses a little; the
    # clipped hedge is stiff.
    tip = np.clip(mesh.vertices[:, 2] / 0.6, 0, 1)
    return with_sway(
        mesh,
        {
            "flowers": 1.0,
            "stems": tip,
            "border-leaves": tip,
            "rose-leaves": 0.35 * tip,
            "roses": 0.45 * tip,
        },
    )


def _hedge(p: Planting, rng: np.random.Generator, add) -> None:
    """A ring of clipped box: a rounded profile swept round the bed inside the kerb, its
    surface pitted and bulged a little (clipped twigs), lighter on top (new growth)."""
    hw, hh = p.width / 2, p.length / 2
    w, h = p.hedge_width, p.hedge_height
    # The profile across the hedge (d: in from the kerb, z: up), outer foot to inner foot.
    a = np.linspace(0, np.pi, 9)
    prof_d = w / 2 - (w / 2) * np.cos(a) * 1.0
    prof_z = np.minimum(h, h * 0.25 + (h * 0.85) * np.sin(a) ** 0.35)
    prof_z[0] = prof_z[-1] = 0.0
    # The path round the bed, a little in from the kerb's inside face, corners kept square.
    inset = p.kerb + 0.04  # clear of the kerb, bumps and all
    step = 0.1
    corners = np.array([[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]]) + [
        [inset, inset],
        [-inset, inset],
        [-inset, -inset],
        [inset, -inset],
    ]
    path, inward = [], []

    def side_normal(i: int) -> np.ndarray:  # inward (the corners run anticlockwise)
        tdir = corners[(i + 1) % 4] - corners[i]
        tdir = tdir / np.linalg.norm(tdir)
        return np.array([-tdir[1], tdir[0]])

    for i in range(4):
        a0, a1 = corners[i], corners[(i + 1) % 4]
        # The corner: the profile laid along the mitre (√2 longer), then the side's own
        # sections kept a hedge's width from either corner, so the inner edge never folds.
        path.append(a0)
        inward.append(side_normal(i) + side_normal(i - 1))
        side = np.linalg.norm(a1 - a0)
        n = max(2, int((side - 2 * w) / step))
        for d in np.linspace(w, side - w, n):
            path.append(a0 + (a1 - a0) * d / side)
            inward.append(side_normal(i))
    path, inward = np.array(path), np.array(inward)
    m, k = len(path), len(prof_d)
    # Seen from the bed's corners the band turns sharply; the noise hides the mitre.
    bumps = rng.normal(0, 1, (m, k))
    bumps = (bumps + np.roll(bumps, 1, 0) + np.roll(bumps, -1, 0)) / 3
    xy = path[:, None, :] + inward[:, None, :] * prof_d[None, :, None]
    z = np.broadcast_to(prof_z[None, :], (m, k)).copy()
    # Displace along the profile's outward normal (in d and z), not at the feet.
    nd = np.gradient(prof_z)
    nz = -np.gradient(prof_d)
    nn = np.hypot(nd, nz) + 1e-9
    nd, nz = nd / nn, nz / nn  # pointing out of the hedge
    amp = 0.03 * bumps
    amp[:, [0, -1]] = 0.0
    xy = xy - inward[:, None, :] * (amp * nd[None, :])[..., None]
    z = z + amp * nz[None, :]
    v = np.concatenate([xy, z[..., None]], axis=-1).reshape(-1, 3)
    i = (np.arange(m)[:, None] * k + np.arange(k - 1)[None, :]).reshape(-1)
    j = ((np.arange(m)[:, None] + 1) % m * k + np.arange(k - 1)[None, :]).reshape(-1)
    f = np.concatenate([np.stack([i, i + 1, j + 1], 1), np.stack([i, j + 1, j], 1)])
    dark, light = (np.array(hex_to_rgb(c), dtype=np.float64) for c in HEDGE)
    top = np.clip(z / h, 0, 1).reshape(-1)
    shade = (0.55 + 0.45 * top) * rng.uniform(0.85, 1.15, len(top)) + 0.25 * bumps.reshape(-1)
    rgb = dark + (light - dark) * np.clip(shade, 0, 1.3)[:, None]
    add(v, f, _rgba(rgb), "hedge")


def _roses(p: Planting, rng: np.random.Generator, add) -> None:
    """Rose bushes in two rows along the bed: a squat ball of leaves, a few blooms on top,
    each bush one colour (crimson, pink or white), clear of the trees' trunks."""
    leaf = np.array(hex_to_rgb("#3a5a2a"), dtype=np.float64)
    blooms = [np.array(hex_to_rgb(c), dtype=np.float64) for c in ROSES]
    ball_v, ball_f = _ball()
    inner = p.length / 2 - p.kerb - p.hedge_width - 0.45
    for x in (-p.rose_rows, p.rose_rows):
        for y in np.arange(-inner, inner + 1e-9, p.rose_spacing):
            c = np.array([x + rng.normal(0, 0.06), y + rng.normal(0, 0.06)])
            if any(np.hypot(*(c - t)) < 0.7 for t in p.clear_of):
                continue
            r, ht = rng.uniform(0.24, 0.32), rng.uniform(0.5, 0.7)
            # A dark heart (the bush's shaded inside), then leaves in a squashed ball's shell.
            core = ball_v * [r * 0.8, r * 0.8, ht * 0.62] + [c[0], c[1], ht * 0.3]
            core[:, 2] = np.maximum(core[:, 2], 0.0)
            add(core, ball_f, _rgba(np.tile(leaf * 0.55, (len(core), 1))), "rose-leaves")
            n = 260
            d = _unit(rng.normal(0, 1, (n, 3)))
            d[:, 2] = np.abs(d[:, 2]) * 0.9 + 0.1
            depth = rng.uniform(0.85, 1.05, (n, 1))
            at = np.column_stack([c[0] + d[:, 0] * r, c[1] + d[:, 1] * r, d[:, 2] * ht * 0.85])
            at[:, :2] = c + (at[:, :2] - c) * depth
            lv, lf = _leaves(at, d, None, (0.09, 0.05), rng)
            out = np.clip(d[:, 2], 0, 1)
            lc = leaf[None, :] * (0.7 + 0.45 * out * rng.uniform(0.85, 1.15, n))[:, None]
            add(lv, lf, _rgba(np.repeat(lc, 4, axis=0)), "rose-leaves")
            colour = blooms[rng.choice(len(blooms), p=(0.5, 0.35, 0.15))]
            for _ in range(rng.integers(9, 15)):
                bd = _unit(np.array([rng.normal(0, 0.7), rng.normal(0, 0.7), 1.0]))
                at = np.array(
                    [c[0] + bd[0] * r * 0.95, c[1] + bd[1] * r * 0.95, ht * 0.85 * bd[2] + 0.01]
                )
                size = rng.uniform(0.04, 0.055)
                bv = ball_v * [size, size, size * 0.7] + at
                shade = colour * rng.uniform(0.88, 1.05)
                add(bv, ball_f, np.tile(_rgba(shade[None, :])[0], (len(bv), 1)), "roses")


def _border_flowers(p: Planting, rng: np.random.Generator, add) -> None:
    """Irises and tulips in clumps along the inside of the hedge: sword leaves and stems,
    the irises' three falls and three standards, the tulips' cups."""
    stem = np.array(hex_to_rgb(STEM), dtype=np.float64)
    iris = [np.array(hex_to_rgb(c), dtype=np.float64) for c in IRIS]
    tulips = [np.array(hex_to_rgb(c), dtype=np.float64) for c in TULIP]
    off = p.kerb + p.hedge_width + 0.18
    hw, hh = p.width / 2 - off, p.length / 2 - off
    spots = []
    for y in np.arange(-hh, hh + 1e-9, 0.55):
        spots += [(-hw, y), (hw, y)]
    for x in np.arange(-hw + 0.55, hw - 0.3, 0.55):
        spots += [(x, -hh), (x, hh)]
    for k, (x, y) in enumerate(spots):
        c = np.array([x, y]) + rng.normal(0, 0.05, 2)
        if any(np.hypot(*(c - t)) < 0.6 for t in p.clear_of):
            continue
        is_iris = k % 4 < 2  # pairs of clumps, alternating
        # Leaves: thin upright blades (irises' swords; tulips' broad, lower).
        nblades = 5 if is_iris else 3
        for _ in range(nblades):
            lean = rng.normal(0, 0.18, 2)
            tall = rng.uniform(0.35, 0.5) if is_iris else rng.uniform(0.18, 0.26)
            wide = 0.025 if is_iris else 0.045
            base = np.array([*(c + rng.normal(0, 0.04, 2)), 0.0])
            side = _unit(np.array([*rng.normal(0, 1, 2), 0.0]))
            tip = base + np.array([lean[0], lean[1], 1.0]) * tall
            v = np.array([base - side * wide, base + side * wide, tip])
            add(
                v,
                np.array([[0, 1, 2]]),
                _rgba(np.tile(stem * rng.uniform(0.85, 1.15), (3, 1))),
                "border-leaves",
            )
        for _ in range(2 if is_iris else 3):
            top = np.array(
                [
                    *(c + rng.normal(0, 0.05, 2)),
                    rng.uniform(0.5, 0.65) if is_iris else rng.uniform(0.32, 0.4),
                ]
            )
            foot = np.array([top[0], top[1], 0.0])
            side = _unit(np.array([*rng.normal(0, 1, 2), 0.0]))
            sv = np.array(
                [foot - side * 0.005, foot + side * 0.005, top + side * 0.004, top - side * 0.004]
            )
            add(sv, np.array([[0, 1, 2], [0, 2, 3]]), _rgba(np.tile(stem * 0.9, (4, 1))), "stems")
            turn = rng.uniform(0, 2 * np.pi)
            pv, pf, pc = [], [], []
            if is_iris:
                for j in range(6):
                    ang = turn + j * np.pi / 3
                    out = np.array([np.cos(ang), np.sin(ang), 0.0])
                    fall = j % 2 == 0  # falls droop out and down; standards stand up
                    tip = top + out * (0.06 if fall else 0.025) + [0, 0, -0.035 if fall else 0.06]
                    sd = np.array([-out[1], out[0], 0.0]) * (0.022 if fall else 0.016)
                    base_i = len(pv)
                    pv += [top + sd * 0.4, top - sd * 0.4, tip + sd, tip - sd]
                    pf += [[base_i, base_i + 2, base_i + 1], [base_i + 1, base_i + 2, base_i + 3]]
                    col = iris[0] if fall else iris[1]
                    pc += [col] * 4
                    if fall:  # the beard, a yellow fleck on each fall
                        pc[-4] = pc[-3] = iris[2]
            else:
                colour = tulips[rng.integers(len(tulips))] * rng.uniform(0.9, 1.05)
                for j in range(6):
                    ang = turn + j * np.pi / 3
                    out = np.array([np.cos(ang), np.sin(ang), 0.0])
                    sd = np.array([-out[1], out[0], 0.0]) * 0.02
                    base_i = len(pv)
                    lo = top + out * 0.012
                    hi = top + out * 0.024 + [0, 0, 0.055]
                    pv += [lo + sd * 0.6, lo - sd * 0.6, hi + sd, hi - sd]
                    pf += [[base_i, base_i + 2, base_i + 1], [base_i + 1, base_i + 2, base_i + 3]]
                    pc += [colour * (0.85 if j % 2 else 1.0)] * 4
            add(np.array(pv), np.array(pf), _rgba(np.array(pc)), "flowers")
