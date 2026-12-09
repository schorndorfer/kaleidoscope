"""Path-trace shots of a tour (godot/tours/*.json) in Blender Cycles: the same views, camera
moves, sun and exposures as the Godot tour, for the most beautiful version of a shot (true
bounced light, the sun's soft disc, coloured glass, optional volumetric light shafts).

Run inside Blender (headless); it skips frames already rendered, so it can be stopped and
resumed:

    blender -b -P blender/render_tour.py -- \\
        --glb web/public/assets/persia/spaces/nasir-al-mulk.glb \\
        --layout web/public/assets/persia/layouts/nasir-al-mulk.json \\
        --tour godot/tours/nasir-al-mulk.json --shots 2,6,8 --out frames/ \\
        [--size 1920x1080] [--fps 24] [--samples 48] [--haze 0.02] [--only 0]

Frames are named <shot>-<frame>.png. The camera follows the Godot walker's conventions (yaw
0 looks toward -z, a walk of 1 is 1.6 m/s), without collision: the tour's walks are short.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reference_render import SKY_STRENGTH, load_space, to_blender  # noqa: E402
from sunlight import add_latitude, chosen_latitude, sun_direction  # noqa: E402

WALK_SPEED = 1.6  # m/s, as godot/walker.gd


def aim(sun_obj, hour: float, day: int, latitude: float, watts: float) -> None:
    """The sun toward ``hour`` on ``day``, dimmed near the horizon as the viewers dim it."""
    toward = sun_direction(hour, day, latitude)
    sun_obj.rotation_euler = (-to_blender(toward)).to_track_quat("-Z", "Y").to_euler()
    elev = math.degrees(math.asin(toward[1]))
    strength = min(1.0, max(0.0, elev / 8.0)) ** 2 * (3 - 2 * min(1.0, max(0.0, elev / 8.0)))
    sun_obj.data.energy = watts * strength


def add_haze(scene, layout: dict, density: float) -> None:
    """Thin volumetric air in each roofed room, for light shafts (Cycles scatters the sun,
    coloured by the glass, inside it)."""
    mat = bpy.data.materials.new("haze")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    vol = nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = 0.5  # dust scatters forward
    links.new(vol.outputs["Volume"], out.inputs["Volume"])
    for room in layout["rooms"]:
        if room.get("sky"):
            continue
        xs = [x for x, _ in room["floor"]]
        zs = [z for _, z in room["floor"]]
        level = room.get("level", 0.0)
        centre = to_blender(
            ((min(xs) + max(xs)) / 2, level + room["height"] / 2, (min(zs) + max(zs)) / 2)
        )
        bpy.ops.mesh.primitive_cube_add(location=centre)
        box = bpy.context.active_object
        box.scale = ((max(xs) - min(xs)) / 2, (max(zs) - min(zs)) / 2, room["height"] / 2)
        box.data.materials.append(mat)
        box.name = f"haze-{room['id']}"


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", required=True)
    ap.add_argument("--layout", required=True)
    add_latitude(ap)
    ap.add_argument("--tour", required=True)
    ap.add_argument("--shots", required=True, help="comma-separated indices into the tour")
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--sun", type=float, default=5.0, help="W/m²")
    ap.add_argument("--exposure", type=float, default=1.0, help="stops, on top of each shot's own")
    ap.add_argument("--haze", type=float, default=0.0, help="volumetric density in roofed rooms")
    ap.add_argument("--only", type=int, default=-1, help="render just this frame of each shot")
    args = ap.parse_args(argv)

    with open(args.layout) as f:
        layout = json.load(f)
    with open(args.tour) as f:
        shots = json.load(f)["shots"]
    views = {v["id"]: v for v in layout["views"]}
    first = shots[int(args.shots.split(",")[0])]
    latitude = chosen_latitude(args)
    scene = load_space(args.glb, first["hour"], first["day"], latitude, args.sun)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = SKY_STRENGTH
    if args.haze > 0:
        add_haze(scene, layout, args.haze)

    cam_data = bpy.data.cameras.new("camera")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle_y = math.radians(60)  # as the Godot walker's
    cam_data.clip_start = 0.1
    cam = bpy.data.objects.new("camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    sun_obj = bpy.data.objects["sun"]

    w, h = (int(v) for v in args.size.split("x"))
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.use_persistent_data = True  # keep the scene built between frames
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 16
    os.makedirs(args.out, exist_ok=True)

    for index in (int(s) for s in args.shots.split(",")):
        shot = shots[index]
        view = views[shot["view"]]
        eye = list(view["eye"])
        d = [view["target"][i] - view["eye"][i] for i in range(3)]
        yaw0 = math.atan2(-d[0], -d[2])
        pitch0 = math.atan2(d[1], math.hypot(d[0], d[2]))
        frames = round(shot["seconds"] * args.fps)
        scene.view_settings.exposure = shot.get("exposure", 0.0) + args.exposure
        for f in range(frames):
            if args.only >= 0 and f != args.only:
                continue
            path = os.path.join(args.out, f"{index:02d}-{f:04d}.png")
            if os.path.exists(path):
                continue
            t = f / args.fps
            yaw = yaw0 + math.radians(shot.get("pan", 0.0)) * t
            pitch = pitch0 + math.radians(shot.get("tilt", 0.0)) * t
            # The walk goes along the starting yaw (the tour's walks don't pan).
            walked = WALK_SPEED * shot.get("walk", 0.0) * t
            x = eye[0] - math.sin(yaw0) * walked
            z = eye[2] - math.cos(yaw0) * walked
            look = (
                -math.sin(yaw) * math.cos(pitch),
                math.sin(pitch),
                -math.cos(yaw) * math.cos(pitch),
            )
            cam.location = to_blender((x, eye[1], z))
            cam.rotation_euler = to_blender(look).to_track_quat("-Z", "Y").to_euler()
            aim(
                sun_obj,
                shot["hour"] + shot.get("hours", 0.0) * t / shot["seconds"],
                shot["day"],
                latitude,
                args.sun,
            )
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            print("PL frame", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
