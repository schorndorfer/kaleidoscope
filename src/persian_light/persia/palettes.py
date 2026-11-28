"""Stained-glass palettes named for the cities whose glass and tile inspired them."""

from __future__ import annotations

import math

from numpy.typing import ArrayLike

PALETTES: dict[str, tuple[str, ...]] = {
    "Shiraz": ("#1f4fa8", "#d63a5a", "#f2b134", "#2a9d6f", "#7a3fa0", "#f6e7c1"),
    "Isfahan": ("#1d8fa3", "#1b3a8c", "#e9a23b", "#f3efe2", "#3c6e3a", "#b8432f"),
    "Kashan": ("#9e1b32", "#d9a521", "#1f5e4a", "#2d2a6e", "#e87a2b", "#efe0b8"),
}
LEAD = "#1a1410"
WOOD = "#3b2414"

RGB = tuple[int, int, int]


def hex_to_rgb(color: str) -> RGB:
    v = int(color.lstrip("#"), 16)
    return (v >> 16) & 255, (v >> 8) & 255, v & 255


def rgb_to_hex(rgb: RGB) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def cell_colors(palette: str, rank: int) -> tuple[str, str, str]:
    """(tile fill, star fill, rosette fill) for a cell of the given rank."""
    p = PALETTES[palette]
    return (p[0], p[1], p[2]) if rank == 0 else (p[3], p[2], p[5])


def jitter_factor(center: ArrayLike, amount: float = 0.12) -> float:
    """Deterministic brightness variation per cell, like hand-made glass."""
    x, y = float(center[0]), float(center[1])  # type: ignore[index]
    s = math.sin(x * 12.9898 + y * 78.233) * 43758.5453
    return 1 - amount + 2 * amount * (s - math.floor(s))


def shade(color: str, factor: float) -> RGB:
    r, g, b = hex_to_rgb(color)
    return tuple(max(0, min(255, round(c * factor))) for c in (r, g, b))  # type: ignore[return-value]


# Girih: the strap-enclosed ground shares one colour; enclosed shapes take their tile's.
GIRIH_SLOTS = {"ground": 0, "decagon": 1, "bowtie": 2, "hexagon": 4, "pentagon": 3, "rhombus": 5}


def girih_color(palette: str, tile_kind: str, ground: bool) -> str:
    return PALETTES[palette][GIRIH_SLOTS["ground" if ground else tile_kind]]
