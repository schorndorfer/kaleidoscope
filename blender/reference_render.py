"""A path-traced reference of a space, for the fidelity spike (pl-ocm): what full bounced
light looks like, to compare with the web viewer from the same view, sun and date.

Run inside Blender (headless):

    blender -b -P blender/reference_render.py -- \\
        --glb web/public/assets/persia/spaces/nasir-al-mulk.glb \\
        --layout web/public/assets/persia/layouts/nasir-al-mulk.json \\
        --view glass --hour 9.5 --day 355 --out /tmp/glass.png

It uses only what the core exported: the space glTF and the layout's named views. The sun
comes from the same low-precision formula as the viewer (web/src/sun.ts) and the core
(core/sunlight.py). Stained glass becomes coloured transparent glass, so the sun through
it is coloured in shadows and bounces, as the viewer's per-pixel trace colours it directly.
"""

from __future__ import annotations

import argparse
import json
import math
import sys

import bpy
from mathutils import Vector

SHIRAZ_LATITUDE = 29.6


def sun_direction(
    hour: float, day: int, latitude: float = SHIRAZ_LATITUDE
) -> tuple[float, float, float]:
    """Unit vector toward the sun, world axes (y up, x east, z south: core/frame.py, pl-5xc)."""
    deg = math.pi / 180
    decl = -23.44 * deg * math.cos(2 * math.pi / 365 * (day + 10))
    ha = 15 * deg * (hour - 12)
    lat = latitude * deg
    sin_elev = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(ha)
    elev = math.asin(sin_elev)
    az = math.pi + math.atan2(
        math.sin(ha), math.cos(ha) * math.sin(lat) - math.tan(decl) * math.cos(lat)
    )
    return (math.cos(elev) * math.sin(az), sin_elev, -math.cos(elev) * math.cos(az))


def to_blender(v) -> Vector:
    """glTF / world (x, y up, z) → Blender (x, −z, y up), as the glTF importer converts."""
    return Vector((v[0], -v[2], v[1]))


def stained_glass() -> None:
    """Every glass material becomes transparent glass tinted by its texture: clear outside
    the windows (alpha 0), coloured where the glass is."""
    for mat in bpy.data.materials:
        if not mat.name.startswith("glass-") or not mat.use_nodes:
            continue
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        image = next((n for n in nodes if n.type == "TEX_IMAGE"), None)
        out = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
        if image is None:
            continue
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (1, 1, 1, 1)
        links.new(image.outputs["Alpha"], mix.inputs["Factor"])
        links.new(image.outputs["Color"], mix.inputs["B"])
        glass = nodes.new("ShaderNodeBsdfTransparent")
        links.new(mix.outputs["Result"], glass.inputs["Color"])
        links.new(glass.outputs["BSDF"], out.inputs["Surface"])


SKY_STRENGTH = 0.8


def load_space(glb: str, hour: float, day: int, sun_strength: float):
    """A fresh scene: the space glTF with stained glass, the sun at ``hour`` on ``day`` and
    a plain blue sky, rendered by Cycles on the GPU when there is one."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glb)
    stained_glass()
    scene = bpy.context.scene

    # The sun: a distant light along −(toward the sun), the sun's own half-degree disc.
    toward = to_blender(sun_direction(hour, day))
    lamp = bpy.data.lights.new("sun", "SUN")
    lamp.energy = sun_strength
    lamp.angle = math.radians(0.53)
    lamp.color = (1.0, 0.93, 0.85)
    sun = bpy.data.objects.new("sun", lamp)
    sun.rotation_euler = (-toward).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)

    # The sky: a plain blue dome, lighting the court and coming in through the openings.
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.45, 0.62, 1.0, 1)
    background.inputs["Strength"].default_value = SKY_STRENGTH
    scene.world = world

    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = "GPU"
    except Exception as e:  # no GPU: the CPU renders it, slower
        print("GPU unavailable:", e)
    return scene


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--glb", required=True)
    ap.add_argument("--layout", required=True)
    ap.add_argument("--view", default="glass")
    ap.add_argument("--hour", type=float, default=9.5)
    ap.add_argument("--day", type=int, default=355)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="714x888")
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--sun", type=float, default=5.0, help="sun strength, W/m²")
    ap.add_argument("--exposure", type=float, default=0.0)
    ap.add_argument(
        "--standard",
        action="store_true",
        help="no tone curve (Blender's default is AgX): scene-linear values, to compare with "
        "the viewer's ?tonemap=none",
    )
    ap.add_argument(
        "--diffuse-only",
        action="store_true",
        help="no specular reflection on any surface, as the viewers draw them (Godot's shader is "
        "diffuse only): to compare the diffuse light alone",
    )
    args = ap.parse_args(argv)

    scene = load_space(args.glb, args.hour, args.day, args.sun)
    if args.diffuse_only:
        for mat in bpy.data.materials:
            if mat.use_nodes and not mat.name.startswith("glass"):
                for node in mat.node_tree.nodes:
                    if node.type == "BSDF_PRINCIPLED":
                        node.inputs["Specular IOR Level"].default_value = 0.0

    # The camera at the layout's view: the viewer's 60° vertical field of view.
    with open(args.layout) as f:
        layout = json.load(f)
    view = next(v for v in layout["views"] if v["id"] == args.view)
    eye, target = to_blender(view["eye"]), to_blender(view["target"])
    cam_data = bpy.data.cameras.new("camera")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle_y = math.radians(60)
    cam_data.clip_start = 0.1
    cam = bpy.data.objects.new("camera", cam_data)
    cam.location = eye
    cam.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam

    w, h = (int(v) for v in args.size.split("x"))
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 16
    scene.view_settings.exposure = args.exposure
    if args.standard:
        scene.view_settings.view_transform = "Standard"
    scene.render.filepath = args.out
    bpy.ops.render.render(write_still=True)
    print("WROTE", args.out, "sun", tuple(round(c, 3) for c in sun_direction(args.hour, args.day)))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
