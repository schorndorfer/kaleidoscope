"""Bake the roofed rooms' indirect light into grids of probes, for the web viewer. Each probe
stores the light arriving from six directions (an "ambient cube": ±x, ±y, ±z), so the viewer
can light any surface by its position and normal, whatever geometry it draws (it builds its
rooms from the layout, not from the space glTF).

Run inside Blender (headless):

    blender -b -P blender/bake_bounce.py -- \\
        --glb web/public/assets/persia/spaces/nasir-al-mulk.glb \\
        --layout web/public/assets/persia/layouts/nasir-al-mulk.json \\
        --moments "80,172,355@6-18/2" --out web/public/assets/persia/bakes/nasir-al-mulk

Values are Cycles' diffuse light without colour: E/π, the factor that multiplies a surface's
albedo to give its radiance (measured: an upward probe under open sky reads the sky's
radiance, not its irradiance). What it bakes is everything the viewer doesn't already draw
itself: all light minus the sun's direct light (which the viewer traces exactly, per pixel,
through the glass). It comes in two parts, so the viewer can scale each by its own source:

- the **sky's** light, direct and bounced, baked once (the sky is the same at every hour);
- the **sun's bounce** at each moment (a day of the year and a solar hour): all light, minus
  the sun's direct light, minus the sky's part.

All the rooms share one atlas, so the viewer reads six textures however many rooms there are
(WebGPU allows 16 per shader stage): the rooms' grids are stacked along whichever axis
makes it smallest, each at an offset given in the manifest. Files, next to
``<out>.json`` (the manifest: rooms, offsets, atlas size, moments): ``<out>-sky.bin`` and
``<out>-dDDD-hHH.HH.bin``, each float16 RGB, room by room, each room's six grids (one per
direction) x fastest, then y, then z: the probes only; the viewer builds the atlas.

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
from reference_render import SKY_STRENGTH, load_space, to_blender  # noqa: E402
from sunlight import add_latitude, chosen_latitude, sun_direction  # noqa: E402

# World directions (y up), in the order the viewer reads them.
DIRECTIONS = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
PROBE_SIZE = 0.02  # metres: small, so a face's corners sample nearly one point


def roofed_rooms(layout: dict) -> list[str]:
    """The rooms with a roof (no open top to the sky)."""
    return [r["id"] for r in layout["rooms"] if not r.get("sky")]


def probe_grid(layout: dict, room_id: str, spacing: float):
    """Cell centres filling the room's box, from its floor to its height."""
    room = next(r for r in layout["rooms"] if r["id"] == room_id)
    xs = [x for x, _ in room["floor"]]
    zs = [z for _, z in room["floor"]]
    y0 = room.get("level", 0.0)
    lo = np.array([min(xs), y0, min(zs)])
    hi = np.array([max(xs), y0 + room["height"], max(zs)])
    size = np.maximum(np.round((hi - lo) / spacing).astype(int), 1)
    # Centre the grid in the box (the box needn't be a whole number of cells).
    origin = (lo + hi) / 2 - spacing * (size - 1) / 2
    return origin, size


def probe_mesh(grids, spacing: float):
    """One mesh of cubes for every grid in turn: a quad per face with its own four corners,
    faces in DIRECTIONS order, probes x fastest, then y, then z."""
    verts, faces = [], []
    h = PROBE_SIZE / 2
    for origin, size in grids:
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
    # Trace light as the reference render does (reference_render.py), so the bake and the
    # ground truth agree: the windows' glass is alpha-masked, and each layer a path crosses
    # counts as a transparent bounce (Cycles' default allows 8).
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 16
    bpy.ops.object.bake(type="DIFFUSE", pass_filter=passes, target="VERTEX_COLORS")
    colours = np.empty(len(obj.data.vertices) * 4, np.float32)
    obj.data.color_attributes["light"].data.foreach_get("color", colours)
    return colours.reshape(-1, 4, 4)[:, :, :3].mean(axis=1)  # the face's four corners


def light(scene, hour: float, day: int, latitude: float, sun: float, sky: float) -> None:
    """Turn the sun to ``hour`` on ``day`` at strength ``sun``, and the sky to ``sky``."""
    lamp = bpy.data.objects["sun"]
    lamp.rotation_euler = (
        (-to_blender(sun_direction(hour, day, latitude))).to_track_quat("-Z", "Y").to_euler()
    )
    lamp.data.energy = sun
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = sky


def moments(spec: str, latitude: float) -> list[tuple[int, float]]:
    """``"172:8,355:9.5"`` → [(172, 8.0), (355, 9.5)]; ``"80,172,355@6-18/2"`` → those days at
    6, 8, … 18. Moments with the sun below about 3° are dropped (no sun to bounce)."""
    out = []
    if "@" in spec:
        days, hours = spec.split("@")
        span, step = hours.split("/")
        h0, h1 = (float(v) for v in span.split("-"))
        hs = [h0 + k * float(step) for k in range(int(round((h1 - h0) / float(step))) + 1)]
        out = [(int(d), h) for d in days.split(",") for h in hs]
    else:
        out = [(int(d), float(h)) for d, h in (m.split(":") for m in spec.split(","))]
    return [(d, h) for d, h in out if sun_direction(h, d, latitude)[1] > 0.05]


def packing(grids):
    """Stack the grids along whichever axis gives the smallest atlas. Returns the atlas size
    (X, Y, Z) and each grid's offset in it (cells)."""
    sizes = [np.asarray(s, int) for _, s in grids]
    best = None
    for axis in range(3):
        dims = np.max(sizes, axis=0)
        dims[axis] = sum(s[axis] for s in sizes)
        if best is None or np.prod(dims) < np.prod(best[0]):
            offsets, at = [], 0
            for s in sizes:
                offsets.append([at if k == axis else 0 for k in range(3)])
                at += int(s[axis])
            best = (dims, offsets)
    return [int(v) for v in best[0]], best[1]


def outside(scene, grids, spacing: float) -> list[np.ndarray]:
    """For each grid, which probes lie outside their room's shell (above a vault, beyond a
    dome's curve in the box's corners): there the rays meet the backs of faces, or escape.
    Such a probe sees light that can't reach the room, and would leak it into surfaces
    nearby. A probe is outside if it sees a back face and backs + ½ misses ≥ 2 of its six
    rays (one stray back through a gap, or misses out of a window, don't count)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    masks = []
    for origin, size in grids:
        mask = np.zeros((size[2], size[1], size[0]), bool)
        for k in range(size[2]):
            for j in range(size[1]):
                for i in range(size[0]):
                    p = to_blender(origin + spacing * np.array([i, j, k]))
                    backs = misses = 0
                    for d in DIRECTIONS:
                        ray = to_blender(d)
                        hit, _, normal, *_ = scene.ray_cast(depsgraph, p, ray)
                        if not hit:
                            misses += 1
                        elif normal.dot(ray) > 0:
                            backs += 1
                    mask[k, j, i] = backs >= 1 and backs + 0.5 * misses >= 2
        masks.append(mask)
    return masks


def fill_outside(values: np.ndarray, grids, masks) -> np.ndarray:
    """Give each outside probe the mean of its inside neighbours (the six beside it), ring
    by ring inward from the room, so lookups near walls blend only light from inside."""
    values = values.copy()
    start = 0
    for (_, (nx, ny, nz)), mask in zip(grids, masks, strict=True):
        n = nx * ny * nz
        block = values[start * 6 : (start + n) * 6].reshape(nz, ny, nx, 6, 3)
        bad = mask.copy()
        while bad.any() and not bad.all():
            good = ~bad
            total = np.zeros_like(block)
            count = np.zeros(bad.shape)
            for axis in range(3):
                for step in (1, -1):
                    shifted_good = np.roll(good, step, axis)
                    shifted = np.roll(block * good[..., None, None], step, axis)
                    # np.roll wraps round: drop what wrapped from the far side.
                    edge = [slice(None)] * 3
                    edge[axis] = 0 if step == 1 else -1
                    shifted_good[tuple(edge)] = False
                    shifted[tuple(edge)] = 0
                    total += shifted
                    count += shifted_good
            ready = bad & (count > 0)
            block[ready] = total[ready] / count[ready][:, None, None]
            bad &= ~ready
        values[start * 6 : (start + n) * 6] = block.reshape(-1, 3)
        start += n
    return values


def by_room(values: np.ndarray, grids) -> np.ndarray:
    """(probe × direction, rgb) for every grid in turn → for each room in turn, its six grids
    (direction, z, y, x, rgb), flattened: the probes only, no padding (the viewer places them
    in its atlas at the offsets in the manifest)."""
    parts, start = [], 0
    for _, (nx, ny, nz) in grids:
        n = nx * ny * nz
        block = values[start * 6 : (start + n) * 6].reshape(nz, ny, nx, 6, 3)
        parts.append(block.transpose(3, 0, 1, 2, 4).ravel())
        start += n
    return np.concatenate(parts)


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", required=True)
    ap.add_argument("--layout", required=True)
    add_latitude(ap)
    ap.add_argument("--rooms", default="", help="comma-separated; default every roofed room")
    ap.add_argument(
        "--moments",
        default="172:8",
        help='"day:hour,…" or "day,day@h0-h1/step", e.g. "80,172,355@6-18/2"',
    )
    ap.add_argument("--spacing", type=float, default=0.75)
    ap.add_argument(
        "--keep-outside", action="store_true", help="don't refill probes outside their room"
    )
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--sun", type=float, default=5.0, help="sun strength, W/m²")
    ap.add_argument("--out", required=True, help="the manifest is <out>.json, bakes <out>-*.bin")
    args = ap.parse_args(argv)

    with open(args.layout) as f:
        layout = json.load(f)
    rooms = args.rooms.split(",") if args.rooms else roofed_rooms(layout)
    latitude = chosen_latitude(args)
    todo = moments(args.moments, latitude)
    scene = load_space(args.glb, todo[0][1], todo[0][0], latitude, args.sun)
    grids = [probe_grid(layout, r, args.spacing) for r in rooms]
    size, offsets = packing(grids)
    count = sum(int(np.prod(s)) for _, s in grids)
    print(
        "PL rooms", rooms, "probes", count, "atlas", size, int(np.prod(size)), "moments", len(todo)
    )

    masks = outside(scene, grids, args.spacing)  # before the probes exist to be hit
    print("PL outside their room", {r: int(m.sum()) for r, m in zip(rooms, masks, strict=True)})

    obj = bpy.data.objects.new("probes", probe_mesh(grids, args.spacing))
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

    folder = os.path.dirname(os.path.abspath(args.out))
    stem = os.path.basename(args.out)
    os.makedirs(folder, exist_ok=True)

    def write(values: np.ndarray, name: str) -> str:
        filled = values if args.keep_outside else fill_outside(values, grids, masks)
        by_room(filled, grids).astype(np.float16).tofile(os.path.join(folder, name))
        return name

    # The sky alone (no sun), once.
    light(scene, 12, 80, latitude, 0.0, SKY_STRENGTH)
    sky = bake(obj, scene, {"DIRECT", "INDIRECT"}, args.samples)
    sky_file = write(sky, f"{stem}-sky.bin")
    print("PL baked sky, mean", sky.mean(axis=0).round(3).tolist())

    bakes = []
    for day, hour in todo:
        # All light, then the sun's direct light alone: the rest, less the sky, is the sun's
        # bounce.
        light(scene, hour, day, latitude, args.sun, SKY_STRENGTH)
        everything = bake(obj, scene, {"DIRECT", "INDIRECT"}, args.samples)
        light(scene, hour, day, latitude, args.sun, 0.0)
        sun_direct = bake(obj, scene, {"DIRECT"}, max(args.samples // 4, 8))
        bounce = np.maximum(everything - sun_direct - sky, 0.0)
        name = write(bounce, f"{stem}-d{day:03d}-h{hour:05.2f}.bin")
        bakes.append(
            {
                "day": day,
                "hour": hour,
                "toward_sun": list(sun_direction(hour, day, latitude)),
                "file": name,
            }
        )
        print("PL baked", day, hour, "mean", bounce.mean(axis=0).round(3).tolist())

    room_meta = [
        {"id": room, "origin": origin.tolist(), "size": cells.tolist(), "offset": offset}
        for room, (origin, cells), offset in zip(rooms, grids, offsets, strict=True)
    ]
    meta = {
        "spacing": args.spacing,
        "atlas": size,  # X, Y, Z cells
        "rooms": room_meta,
        "directions": DIRECTIONS,
        "sun": args.sun,  # W/m² (sun bakes); the sky bake is for the full day's sky
        "sky": sky_file,
        "bakes": bakes,
    }
    with open(args.out + ".json", "w") as f:
        json.dump(meta, f, indent=1)
    print("PL wrote", args.out + ".json", len(bakes), "bakes")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
