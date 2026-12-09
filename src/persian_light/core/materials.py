"""Surface textures generated from noise: plaster and stone paving, each a seamless tile that
repeats at a true scale in metres (renderers give surfaces UVs in metres divided by the
tile's size).

Seamless by construction: the noise is shaped in frequency space (random noise, its spectrum
filtered, transformed back), and a discrete Fourier transform is periodic, so the texture
wraps exactly at its edges. Deterministic: the same seed gives the same texture.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class Tile:
    """A generated surface: its texture and how many metres it covers each way."""

    image: Image.Image
    metres: float


def value_noise(shape: tuple[int, int], cell: float, rng: np.random.Generator) -> np.ndarray:
    """Smooth noise in 0…1: random values on a grid ``cell`` pixels apart, interpolated."""
    h, w = shape
    gh, gw = int(h / cell) + 2, int(w / cell) + 2
    grid = Image.fromarray((rng.random((gh, gw)) * 255).astype(np.uint8))
    big = grid.resize((round(gw * cell), round(gh * cell)), Image.Resampling.BICUBIC)
    return np.asarray(big, dtype=np.float64)[:h, :w] / 255


def periodic_noise(size: int, scale_px: float, rng: np.random.Generator) -> np.ndarray:
    """Seamless noise, values about −1..1, with features about ``scale_px`` across."""
    white = rng.normal(0, 1, (size, size))
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    radius = np.hypot(fx, fy) * scale_px
    spectrum = np.fft.fft2(white) * np.exp(-(radius**2))
    out = np.real(np.fft.ifft2(spectrum))
    return out / max(1e-9, np.abs(out).max())


def _hex(color: str) -> np.ndarray:
    h = color.lstrip("#")
    return np.array([int(h[i : i + 2], 16) for i in (0, 2, 4)], dtype=float)


def _image(rgb: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def plaster(color: str, metres: float = 2.0, px_per_m: int = 256, seed: int = 1) -> Tile:
    """Lime plaster: soft mottling a hand's breadth to an arm's length across (how a trowel
    leaves it), a little warmer and cooler by turns, over a fine sandy grain."""
    rng = np.random.default_rng(seed)
    n = int(metres * px_per_m)
    broad = periodic_noise(n, px_per_m * 0.45, rng)  # ~half-metre patches
    mid = periodic_noise(n, px_per_m * 0.12, rng)
    grain = rng.normal(0, 1, (n, n))
    shade = 1 + 0.055 * broad + 0.03 * mid + 0.018 * grain
    warmth = 0.02 * periodic_noise(n, px_per_m * 0.6, rng)  # warmer here, cooler there
    base = _hex(color)
    rgb = base[None, None, :] * shade[..., None]
    rgb[..., 0] *= 1 + warmth
    rgb[..., 2] *= 1 - warmth
    return Tile(_image(rgb), metres)


def paving(
    color: str,
    slab_m: float = 0.6,
    slabs: int = 4,
    grout_m: float = 0.012,
    px_per_m: int = 256,
    seed: int = 2,
) -> Tile:
    """Square stone slabs, ``slabs`` × ``slabs`` to the tile: each its own shade, with the
    stone's own clouding, darker grout between, and the edges a little worn (lighter where
    feet have rounded them)."""
    rng = np.random.default_rng(seed)
    metres = slab_m * slabs
    n = int(metres * px_per_m)
    y, x = np.mgrid[0:n, 0:n] / px_per_m  # metres
    slab_shade = rng.normal(0, 0.05, (slabs, slabs))
    slab_tint = rng.normal(0, 0.02, (slabs, slabs))
    iy = np.minimum((y // slab_m).astype(int), slabs - 1)
    ix = np.minimum((x // slab_m).astype(int), slabs - 1)
    cloud = periodic_noise(n, px_per_m * 0.18, rng)
    grain = rng.normal(0, 1, (n, n))
    shade = 1 + slab_shade[iy, ix] + 0.05 * cloud + 0.015 * grain
    # Distance to the nearest joint, in metres (joints at multiples of slab_m, wrapping).
    dx = np.minimum(x % slab_m, slab_m - x % slab_m)
    dy = np.minimum(y % slab_m, slab_m - y % slab_m)
    edge = np.minimum(dx, dy)
    worn = np.exp(-edge / 0.02) * 0.06 * (0.5 + 0.5 * periodic_noise(n, px_per_m * 0.05, rng))
    shade = shade + worn
    grout = edge < grout_m / 2
    base = _hex(color)
    rgb = base[None, None, :] * shade[..., None]
    rgb[..., 0] *= 1 + slab_tint[iy, ix]
    rgb[..., 2] *= 1 - slab_tint[iy, ix]
    rgb[grout] = base * 0.55
    return Tile(_image(rgb), metres)
