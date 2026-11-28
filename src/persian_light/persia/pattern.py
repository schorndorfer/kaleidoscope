"""Star patterns: a base tiling plus Hankin stars, ready to colour and export."""

from __future__ import annotations

from dataclasses import dataclass

from numpy.typing import ArrayLike

from persian_light.core.geometry import Array
from persian_light.core.tilings import Tile, TilingSpec, archimedean, circumradius, tile_region
from persian_light.persia.hankin import Star, hankin, rosette

# Contact angles that read well for each tiling (avoiding exactly-degenerate angles).
DEFAULT_ANGLE: dict[str, float] = {
    "4.4.4.4": 62.0,
    "6.6.6": 70.0,
    "4.8.8": 62.0,
    "3.12.12": 62.0,
    "4.6.12": 66.0,
    "3.4.6.4": 62.0,
}

ROSETTE_MIN_SIDES = 8


@dataclass(frozen=True, eq=False)
class Cell:
    tile: Tile
    star: Star
    rosette: Array | None
    rank: int  # 0 for the tiling's largest polygon type, 1 for all others


def edge_for_radius(tiling: str, radius: float) -> float:
    """Edge length that gives the tiling's largest polygon the given circumradius."""
    n = archimedean(tiling).max_sides
    return radius / circumradius(n, 1.0)


def star_pattern(
    tiling: str | TilingSpec,
    contact_angle: float,
    bounds: tuple[float, float, float, float],
    *,
    edge: float = 1.0,
    origin: ArrayLike = (0.0, 0.0),
) -> list[Cell]:
    spec = archimedean(tiling, edge) if isinstance(tiling, str) else tiling
    top = spec.max_sides
    cells = []
    for t in tile_region(spec, bounds, origin):
        star = hankin(t.vertices, contact_angle)
        ros = rosette(t.center, t.sides, star) if t.sides >= ROSETTE_MIN_SIDES else None
        cells.append(Cell(t, star, ros, 0 if t.sides == top else 1))
    return cells
