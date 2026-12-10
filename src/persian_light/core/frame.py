"""From the plan as authored to the renderers' frame (pl-5xc).

Every plan in the core is authored as a map: x east, z north, outlines counter-clockwise
with x to the right and z up. That is how plans are drawn, and the core's own sums (sun,
walls, light, sound) are consistent in it. But Godot, three.js, glTF and Blender are
right-handed with y up, and there x east with z north is a reflection: walking north from
the pool the Glass Hall would stand on your right, the sun would cross the southern sky from
right to left, and the stars would be mirrored. The renderers' frame is therefore **x east,
y up, z south** (north = −z), and everything they read is carried into it here, once, at
export: ``to_engine(layout)``, ``engine_mesh(mesh)``, ``engine_vector(v)``.

The carrying is a reflection z → −z of every position, done so each wall keeps a
right-handed frame: a room's outline is reversed (still counter-clockwise), so each wall
runs the other way, its ``u`` is −Ru and a point x along it is now at −x. Built from those
frames, walls, panes and their textures read as authored (a glass design, an inscription)
while standing where the reflection puts them. Placed meshes are reflected in their own
frame (``engine_mesh``) and turned by −rotation, which composes to the same reflection.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from shapely.geometry import Polygon

from persian_light.core.bays import BayGrid
from persian_light.core.dome import Dome
from persian_light.core.geometry import Array
from persian_light.core.layout import Layout, Opening, Room, View
from persian_light.core.mesh import Mesh
from persian_light.core.panels import GlassPanel, Window


def engine_vector(v: Any) -> tuple[float, float, float]:
    """A point or direction (x, y, z) from the map into the renderers' frame."""
    return (float(v[0]), float(v[1]), -float(v[2]))


def _plan(p: Any) -> tuple[float, float]:
    return (float(p[0]), -float(p[1]))


def _ring(ring: Any) -> tuple[tuple[float, float], ...]:
    """A plan polygon reflected, its turning kept (reflection reverses it; so do we)."""
    return tuple(_plan(p) for p in reversed(tuple(ring)))


def _wall_ring(ring: Any) -> tuple[tuple[float, float], ...]:
    """A polygon in a wall's coordinates, for the wall running the other way: x → −x."""
    return tuple((-float(x), float(y)) for x, y in reversed(tuple(ring)))


@dataclass(frozen=True)
class _Mirrored:
    """A window of any shape, seen along its wall the other way."""

    window: Window
    across: float

    def outline(self, segments: int = 32) -> Array:
        pts = np.asarray(self.window.outline(segments), dtype=float)[::-1]  # keeps its turning
        return np.column_stack([self.across - pts[:, 0], pts[:, 1]])

    def polygon(self, segments: int = 32) -> Polygon:
        return Polygon(self.outline(segments))


def _window(w: Any, across: float = 0.0) -> Any:
    """A window mirrored along its wall: at ``across − x`` (0 on a wall; the circumference
    on a drum, whose angle runs the other way). A window with a ``center_x`` is symmetric about
    it (``core.panels.Window``), so it only moves."""
    if not hasattr(w, "center_x"):
        return _Mirrored(w, across)
    return replace(w, center_x=(across - w.center_x) % across if across else -w.center_x)


def engine_panel(p: GlassPanel) -> GlassPanel:
    """A glass panel on a wall that now runs the other way: its rectangle and windows
    mirrored, the windows kept in their order (so ``doors`` still names the same ones)."""
    return replace(p, x0=-p.x1, x1=-p.x0, windows=tuple(_window(w) for w in p.windows))


def _opening(o: Opening) -> Opening:
    return replace(
        o,
        outlines=tuple(_wall_ring(r) for r in o.outlines),
        panel=engine_panel(o.panel) if o.panel is not None else None,
    )


def _dome(d: Dome) -> Dome:
    # Round the drum from +x toward +z: the angle a becomes −a, so x round it becomes C − x.
    c = d.circumference
    return replace(d, center=_plan(d.center), windows=tuple(_window(w, c) for w in d.windows))


def _bays(b: BayGrid) -> BayGrid:
    return replace(b, zs=tuple(sorted(-z for z in b.zs)))


def _room(r: Room) -> Room:
    n = len(r.floor)
    # Reversed, wall j runs along the old wall n − 2 − j (the involution is its own inverse).
    old = [(n - 2 - j) % n for j in range(n)]
    new_index = {k: j for j, k in enumerate(old)}
    return replace(
        r,
        floor=_ring(r.floor),
        openings={new_index[k]: tuple(_opening(o) for o in ops) for k, ops in r.openings.items()},
        bays=_bays(r.bays) if r.bays is not None else None,
        plain_walls=tuple(sorted(new_index[k] for k in r.plain_walls)),
        dome=_dome(r.dome) if r.dome is not None else None,
        stair=replace(r.stair, foot=new_index[r.stair.foot]) if r.stair is not None else None,
        skylight=(
            replace(r.skylight, oculi=tuple(_ring(o) for o in r.skylight.oculi))
            if r.skylight is not None
            else None
        ),
    )


def to_engine(layout: Layout) -> Layout:
    """The layout in the renderers' frame (see the module docstring). Placed meshes' assets
    must be carried with ``engine_mesh``."""
    if layout.frame == "engine":
        raise ValueError(f"layout {layout.id!r} is already in the renderers' frame")
    return replace(
        layout,
        frame="engine",
        rooms=tuple(_room(r) for r in layout.rooms),
        objects=tuple(
            replace(o, position=engine_vector(o.position), rotation_y=-o.rotation_y)
            for o in layout.objects
        ),
        views=tuple(
            View(v.id, v.name, engine_vector(v.eye), engine_vector(v.target)) for v in layout.views
        ),
        columns=tuple(replace(c, center=_plan(c.center)) for c in layout.columns),
        carpets=tuple(replace(c, center=_plan(c.center)) for c in layout.carpets),
        pools=tuple(replace(p, center=_plan(p.center)) for p in layout.pools),
        beds=tuple(replace(b, center=_plan(b.center)) for b in layout.beds),
        trees=tuple(replace(t, center=_plan(t.center)) for t in layout.trees),
        birds=tuple(
            replace(b, stops=tuple(replace(s, at=engine_vector(s.at)) for s in b.stops))
            for b in layout.birds
        ),
        sounds=tuple(replace(s, position=engine_vector(s.position)) for s in layout.sounds),
        lamps=tuple(replace(p, flame=engine_vector(p.flame)) for p in layout.lamps),
        obstacles=tuple(_ring(o) for o in layout.obstacles),
        solids=tuple(replace(s, z0=-s.z1, z1=-s.z0) for s in layout.solids),
    )


def as_placed(layout: Layout, asset: str, mesh: Mesh) -> Mesh:
    """A mesh asset as the renderers read it: reflected into their frame if ``layout`` places
    it as an object (``engine_mesh``, pl-5xc); trees, birds and columns stand as they are.

    A placed mesh is authored in plan coordinates (x, y, z up) where y runs SOUTH, though the
    layout's z runs north: map (x, height, z) is mesh (x, −z, height), as in ``core.stairs``."""
    return engine_mesh(mesh) if any(o.asset == asset for o in layout.objects) else mesh


def engine_mesh(mesh: Mesh) -> Mesh:
    """A mesh asset reflected in its own frame, for a placed mesh of an engine layout. Mesh
    plan y is −z in the renderers (``core.gltf.PLAN_TO_GLTF``), so y → −y; the faces turn
    the other way to keep facing out; texture coordinates stay, so textures read as authored
    on each face."""
    v = np.array(mesh.vertices, dtype=float)
    v[:, 1] *= -1.0
    return replace(mesh, vertices=v, faces=np.asarray(mesh.faces)[:, ::-1].copy())
