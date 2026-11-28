"""SVG export of star patterns, with separate layers for fills, lead lines and construction."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from persian_light.core.geometry import Array
from persian_light.persia.palettes import LEAD, cell_colors, jitter_factor, rgb_to_hex, shade
from persian_light.persia.pattern import Cell


def _points(poly: Array, x0: float, y0: float, scale: float) -> str:
    p = (np.asarray(poly) - (x0, y0)) * scale
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in p)


def pattern_svg(
    cells: Sequence[Cell],
    bounds: tuple[float, float, float, float],
    palette: str,
    *,
    scale: float = 40.0,
    edge: float = 1.0,
    construction: bool = False,
) -> str:
    """Render cells clipped to ``bounds`` (pattern units) as an SVG string.

    ``scale`` is pixels per pattern unit; ``edge`` is the tiling edge length, used to size
    the lead lines. Layer ids: ``fills``, ``lead`` and, optionally, ``construction``.
    """
    x0, y0, x1, y1 = bounds
    w, h = (x1 - x0) * scale, (y1 - y0) * scale
    lead_w = edge * scale

    fills, lead, cons = [], [], []
    for cell in cells:
        f_tile, f_star, f_ros = cell_colors(palette, cell.rank)
        j = jitter_factor(cell.tile.center)
        tile_pts = _points(cell.tile.vertices, x0, y0, scale)
        star_pts = _points(cell.star.outline, x0, y0, scale)
        fills.append(f'<polygon points="{tile_pts}" fill="{rgb_to_hex(shade(f_tile, j))}"/>')
        fills.append(f'<polygon points="{star_pts}" fill="{rgb_to_hex(shade(f_star, j))}"/>')
        lead.append(f'<polygon points="{tile_pts}" stroke-width="{0.05 * lead_w:.2f}"/>')
        lead.append(f'<polygon points="{star_pts}" stroke-width="{0.08 * lead_w:.2f}"/>')
        if cell.rosette is not None:
            ros_pts = _points(cell.rosette, x0, y0, scale)
            fills.append(f'<polygon points="{ros_pts}" fill="{rgb_to_hex(shade(f_ros, j))}"/>')
            lead.append(f'<polygon points="{ros_pts}" stroke-width="{0.06 * lead_w:.2f}"/>')
        if construction:
            cons.append(f'<polygon points="{tile_pts}"/>')
            for m in (cell.star.midpoints - (x0, y0)) * scale:
                cons.append(f'<circle cx="{m[0]:.2f}" cy="{m[1]:.2f}" r="{0.06 * lead_w:.2f}"/>')

    layers = [
        f'<g id="fills" clip-path="url(#frame)">{"".join(fills)}</g>',
        f'<g id="lead" clip-path="url(#frame)" fill="none" stroke="{LEAD}" '
        f'stroke-linejoin="round">{"".join(lead)}</g>',
    ]
    if construction:
        layers.append(
            '<g id="construction" clip-path="url(#frame)" fill="none" stroke="#7ff0e8" '
            f'stroke-width="{0.03 * lead_w:.2f}" stroke-dasharray="{0.15 * lead_w:.2f}">'
            f"{''.join(cons)}</g>"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.2f} {h:.2f}">'
        f'<defs><clipPath id="frame"><rect width="{w:.2f}" height="{h:.2f}"/></clipPath></defs>'
        f'<rect width="{w:.2f}" height="{h:.2f}" fill="{LEAD}"/>'
        f"{''.join(layers)}</svg>\n"
    )


def muqarnas_plan_svg(spec, *, scale: float = 120.0, margin: float = 0.2) -> str:
    """Plan drawing of a muqarnas hood: rings and cells, coloured by cell kind.

    Drawn as seen from below looking up, with the niche opening at the top of the image.
    """
    from persian_light.persia.muqarnas import COLORS, plan_cells, rings

    r = spec.radius + margin
    w, h = 2 * r * scale, (spec.radius + 2 * margin) * scale

    def pts(poly) -> str:
        p = np.asarray(poly)
        return " ".join(f"{(x + r) * scale:.2f},{(margin - y) * scale:.2f}" for x, y in p)

    cells = "".join(
        f'<polygon points="{pts(c.plan)}" fill="{COLORS[c.kind]}"/>' for c in plan_cells(spec)
    )
    ring_lines = "".join(f'<polyline points="{pts(ring.points)}"/>' for ring in rings(spec))
    edges = "".join(f'<polygon points="{pts(c.plan)}"/>' for c in plan_cells(spec))
    crown_ring = rings(spec)[-1].points
    crown = f'<polygon id="crown" points="{pts(crown_ring)}" fill="{COLORS["crown"]}"/>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.2f} {h:.2f}"><rect width="{w:.2f}" height="{h:.2f}" fill="#f6efe0"/>'
        f'<g id="cells">{cells}{crown}</g>'
        f'<g id="edges" fill="none" stroke="#5a4632" stroke-width="1">{edges}</g>'
        f'<g id="rings" fill="none" stroke="{COLORS["riser"]}" stroke-width="2.5">{ring_lines}</g>'
        "</svg>\n"
    )


def girih_svg(
    tiles,
    bounds: tuple[float, float, float, float],
    palette: str,
    *,
    scale: float = 40.0,
    construction: bool = False,
) -> str:
    """Girih patch clipped to ``bounds`` (unit-edge space, y up) as an SVG string.

    Layers: ``fills`` and ``straps``; with ``construction``, a ``tiles`` layer shows the
    hidden girih tiles that generate the strapwork.
    """
    from persian_light.persia.girih import straps, tile_regions
    from persian_light.persia.palettes import girih_color

    x0, y0, x1, y1 = bounds
    w, h = (x1 - x0) * scale, (y1 - y0) * scale

    def pts(poly) -> str:
        p = np.asarray(poly)
        return " ".join(f"{(x - x0) * scale:.2f},{(y1 - y) * scale:.2f}" for x, y in p)

    fills, lines, outlines = [], [], []
    for t in tiles:
        for r in tile_regions(t):
            color = girih_color(palette, r.tile_kind, r.ground)
            coords = np.asarray(r.polygon.exterior.coords)[:-1]
            fills.append(f'<polygon points="{pts(coords)}" fill="{color}"/>')
        for a, b in straps(t.vertices):
            lines.append(f'<polyline points="{pts([a, b])}"/>')
        if construction:
            outlines.append(f'<polygon points="{pts(t.vertices)}"/>')

    layers = [
        f'<g id="fills" clip-path="url(#frame)">{"".join(fills)}</g>',
        f'<g id="straps" clip-path="url(#frame)" fill="none" stroke="{LEAD}" '
        f'stroke-width="{0.09 * scale:.2f}" stroke-linecap="round">{"".join(lines)}</g>',
    ]
    if construction:
        layers.append(
            '<g id="tiles" clip-path="url(#frame)" fill="none" stroke="#fff3c4" '
            f'stroke-width="{0.03 * scale:.2f}" stroke-dasharray="{0.12 * scale:.2f}">'
            f"{''.join(outlines)}</g>"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
        f'viewBox="0 0 {w:.2f} {h:.2f}">'
        f'<defs><clipPath id="frame"><rect width="{w:.2f}" height="{h:.2f}"/></clipPath></defs>'
        f'<rect width="{w:.2f}" height="{h:.2f}" fill="{LEAD}"/>'
        f"{''.join(layers)}</svg>\n"
    )
