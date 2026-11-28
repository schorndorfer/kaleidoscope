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

from persian_light.persia.palettes import hex_to_rgb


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
