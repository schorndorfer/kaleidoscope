"""Bake a room's indirect light into a grid of probes, for the web viewer (pl-ocm's trial of
baked bounce). Each probe stores the light arriving from six directions (an "ambient cube":
±x, ±y, ±z), so the viewer can light any surface by its position and normal, whatever
geometry it draws (it builds its rooms from the layout, not from the space glTF).

Run inside Blender (headless):

    blender -b -P blender/bake_bounce.py -- \\
        --glb web/public/assets/persia/spaces/nasir-al-mulk.glb \\
        --layout web/public/assets/persia/layouts/nasir-al-mulk.json \\
        --room hall --hour 8 --day 172 --out web/public/assets/persia/bakes/hall

It writes ``<out>.bin`` (float16 RGBA, six 3D grids, x fastest, then y, then z) and
``<out>.json`` (grid origin, spacing, size, and the sun it was baked for).

What it bakes is everything the viewer doesn't already draw itself: all light, minus the
sun's direct light (which the viewer traces exactly, per pixel, through the glass). That is
the sky's light plus every bounce, of sun and sky, coloured by the glass and the room.

Each probe is a tiny cube, invisible to every ray (so it neither blocks light nor shadows
its neighbours); Cycles bakes the light arriving at each face into its corners.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reference_render import load_space, to_blender  # noqa: E402

# World directions (y up), in the order the viewer reads them.
DIRECTIONS = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
PROBE_SIZE = 0.02  # metres: small, so a face's corners sample nearly one point


def probe_grid(layout: dict, room_id: str, spacing: float):
    """Cell centres filling the room's box, from its floor to its height."""
    room = next(r for r in layout["rooms"] if r["id"] == room_id)
    xs = [x for x, _ in room["floor"]]
    zs = [z for _, z in room["floor"]]
    y0 = room.get("level", 0.0)
    lo = np.array([min(xs), y0, min(zs)])
    hi = np.array([max(xs), y0 + room["height"], max(zs)])
    size = np.maximum(np.round((hi - lo) / spacing).astype(int), 1)
    origin = lo + spacing / 2
    return origin, size


def probe_mesh(origin, size, spacing: float):
    """One mesh of cubes, a quad per face with its own four corners, faces in DIRECTIONS
    order, probes x fastest, then y, then z."""
    verts, faces = [], []
    h = PROBE_SIZE / 2
    for k in range(size[2]):
        for j in range(size[1]):
            for i in range(size[0]):
                c = origin + spacing * np.array([i, j, k])
                for d in DIRECTIONS:
                    n = np.array(d, float)
                    # Two axes across the face; a × b = n, so the quad faces along n.
                    a = np.roll(np.abs(n), 1)
                    b = np.cross(n, a)
                    centre = c + n * h
                    corners = [
                        centre + h * (sa * a + sb * b)
                        for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                    ]
                    base = len(verts)
                    verts.extend(tuple(to_blender(p)) for p in corners)
                    faces.append((base, base + 1, base + 2, base + 3))
    mesh = bpy.data.meshes.new("probes")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh


def bake(obj, scene, passes: set[str], samples: int) -> np.ndarray:
    """Bake diffuse lighting (no surface colour) into the probes' corners; one RGB per face."""
    scene.cycles.samples = samples
    bpy.ops.object.bake(type="DIFFUSE", pass_filter=passes, target="VERTEX_COLORS")
    colours = np.empty(len(obj.data.vertices) * 4, np.float32)
    obj.data.color_attributes["light"].data.foreach_get("color", colours)
    return colours.reshape(-1, 4, 4)[:, :, :3].mean(axis=1)  # the face's four corners


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", required=True)
    ap.add_argument("--layout", required=True)
    ap.add_argument("--room", default="hall")
    ap.add_argument("--hour", type=float, default=8.0)
    ap.add_argument("--day", type=int, default=172)
    ap.add_argument("--spacing", type=float, default=0.5)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--sun", type=float, default=5.0, help="sun strength, W/m²")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    with open(args.layout) as f:
        layout = json.load(f)
    scene = load_space(args.glb, args.hour, args.day, args.sun)
    origin, size = probe_grid(layout, args.room, args.spacing)
    print("PL probes", size.tolist(), int(np.prod(size)))

    obj = bpy.data.objects.new("probes", probe_mesh(origin, size, args.spacing))
    scene.collection.objects.link(obj)
    for ray in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
        setattr(obj, f"visible_{ray}", False)
    material = bpy.data.materials.new("probe")
    material.use_nodes = True
    obj.data.materials.append(material)
    obj.data.color_attributes.new("light", "FLOAT_COLOR", "POINT")
    obj.data.attributes.active_color = obj.data.color_attributes["light"]
    for o in scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # All light, then the sun's direct light alone (no sky): the difference is the rest.
    everything = bake(obj, scene, {"DIRECT", "INDIRECT"}, args.samples)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    sun_direct = bake(obj, scene, {"DIRECT"}, max(args.samples // 4, 8))
    rest = np.maximum(everything - sun_direct, 0.0)

    # (probe, direction, rgb) → (direction, z, y, x, rgba), float16.
    grid = rest.reshape(size[2], size[1], size[0], 6, 3).transpose(3, 0, 1, 2, 4)
    rgba = np.concatenate([grid, np.ones(grid.shape[:-1] + (1,), np.float32)], axis=-1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    rgba.astype(np.float16).tofile(args.out + ".bin")
    meta = {
        "room": args.room,
        "origin": origin.tolist(),
        "spacing": args.spacing,
        "size": size.tolist(),
        "directions": DIRECTIONS,
        "hour": args.hour,
        "day": args.day,
        "sun": args.sun,  # W/m², the scale the values are in
    }
    with open(args.out + ".json", "w") as f:
        json.dump(meta, f, indent=1)
    print(
        "PL baked",
        args.out,
        "mean",
        rest.mean(axis=0).round(3).tolist(),
        "max",
        rest.max().round(3),
    )


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
