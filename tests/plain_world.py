"""A second world, plain on purpose (pl-8xw.8): one room, one window of red and blue glass to the
north, a block to cast a shadow. It stands in the empty South Pacific, so the sun comes from the
north. It proves that a world needs only its own package and a place in ``cli.WORLDS``, and
shows the least a world is. Never shipped."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from shapely.geometry import Polygon

from persian_light.core.build import write_ambience, write_layout, write_space, write_surfaces
from persian_light.core.frame import as_placed, to_engine
from persian_light.core.gltf import write_glb
from persian_light.core.layout import Layout, PlacedMesh, Room, View, window_opening
from persian_light.core.mesh import Mesh
from persian_light.core.panels import GlassPanel
from persian_light.core.world import Place, Start, World

RED, BLUE = (210, 40, 40, 255), (40, 70, 210, 255)


@dataclass(frozen=True)
class Pane:
    """A rectangular window, in its wall's coordinates."""

    x0: float
    x1: float
    y0: float
    y1: float

    def outline(self, segments: int = 32) -> np.ndarray:
        x0, x1, y0, y1 = self.x0, self.x1, self.y0, self.y1
        return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])

    def polygon(self, segments: int = 32) -> Polygon:
        return Polygon(self.outline())


PANEL = GlassPanel(-1.0, 1.0, 1.0, 2.5, (Pane(-1.0, 1.0, 1.0, 2.5),))
NORTH = 2  # the wall from (6, 5) to (0, 5)
LAYOUT = Layout(
    "room",
    "Room",
    rooms=(
        Room(
            "room",
            ((0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)),
            3.0,
            openings={NORTH: (window_opening("window", PANEL, ("two-panes",)),)},
        ),
    ),
    objects=(PlacedMesh("block", (1.2, 0.0, 3.5)),),
    views=(View("corner", "Corner", (0.8, 1.6, 0.8), (3.6, 0.9, 4.0)),),
)


def block() -> Mesh:
    """A grey box, half a metre each way and one high."""
    corners = np.array([(x, y, z) for x in (-0.25, 0.25) for y in (-0.25, 0.25) for z in (0, 1)])
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    v = np.array([corners[i] for q in quads for i in q], dtype=float)
    f = np.array([(k, k + a, k + b) for k in range(0, 24, 4) for a, b in ((1, 2), (2, 3))])
    return Mesh(v, f, np.full((24, 4), (150, 150, 150, 255), np.uint8), ["block"] * 12)


def build(out_dir: Path) -> list[dict[str, Any]]:
    (out_dir / "glass").mkdir(parents=True, exist_ok=True)
    glass = Image.new("RGBA", PANEL.size_px, RED)
    glass.paste(BLUE, (glass.width // 2, 0, glass.width, glass.height))
    glass.save(out_dir / "glass/two-panes.png")
    shade = Image.new("RGBA", (256, 64), (0, 0, 0, 255))
    shade.paste(RED, (32, 8, 96, 56))
    shade.save(out_dir / "glass/shade-plain.png")
    layout = to_engine(LAYOUT)
    write_glb(as_placed(layout, "block", block()), out_dir / "block.glb")
    data, entries = write_layout(out_dir, layout)
    return [
        {
            "id": "two-panes",
            "kind": "glass",
            "path": "glass/two-panes.png",
            "panel": {"x0": PANEL.x0, "x1": PANEL.x1, "y0": PANEL.y0, "y1": PANEL.y1},
        },
        {"id": "shade-plain", "kind": "shade", "path": "glass/shade-plain.png"},
        {"id": "block", "kind": "mesh", "path": "block.glb"},
        *write_ambience(out_dir),
        *write_surfaces(out_dir),
        *entries,
        write_space(out_dir, layout, data, {"block": block()}, {"two-panes": glass}),
    ]


PLAIN = World(
    id="plain",
    title="Plain",
    place=Place("The South Pacific", latitude=-40.0, longitude=-120.0),
    year=1950,
    start=Start(space="room", view="corner", day=172, hour=12.0),
    shade="shade-plain",
    license="CC0-1.0",
    build=build,
)
