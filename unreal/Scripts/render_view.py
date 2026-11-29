"""Render a layout view of the space level with Lumen, for the fidelity spike (pl-ocm).

Run in the editor (it needs a renderer), after Scripts/explore.py has imported the glTF:

    PL_LAYOUT=... PL_VIEW=glass PL_HOUR=9.5 PL_DAY=355 PL_OUT=/tmp/glass.png \\
        UnrealEditor PersianLight.uproject -ExecutePythonScript=Scripts/render_view.py

The sun comes from the same formula as the viewer and the Blender reference; the camera
is the layout's view with the viewer's field of view; exposure is fixed (no eye
adaptation), so renders compare like for like.
"""

import json
import math
import os

import unreal

SHIRAZ_LATITUDE = 29.6


def AXES(x, y, z):
    """glTF / world axes (metres, y up, north = +z, east = +x) → Unreal (cm, z up), as the
    Interchange glTF import brought them in (Scripts/explore.py: the vestibule's floor at
    world (19.1, 0, 21) lands at (1910, 2100, 0), the hammam's at (34.7, −3, 24) at
    (3470, 2400, −300)). Swapping y and z also turns right-handed into Unreal's left-handed."""
    return unreal.Vector(x * 100, z * 100, y * 100)


def sun_direction(hour, day, latitude=SHIRAZ_LATITUDE):
    deg = math.pi / 180
    decl = -23.44 * deg * math.cos(2 * math.pi / 365 * (day + 10))
    ha = 15 * deg * (hour - 12)
    lat = latitude * deg
    s = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(ha)
    elev = math.asin(s)
    az = math.pi + math.atan2(
        math.sin(ha), math.cos(ha) * math.sin(lat) - math.tan(decl) * math.cos(lat)
    )
    return (math.cos(elev) * math.sin(az), s, math.cos(elev) * math.cos(az))


def to_unreal(p):
    return AXES(*p)


def look_rotation(direction):
    """The rotator whose forward (+X) points along ``direction``."""
    d = direction
    yaw = math.degrees(math.atan2(d.y, d.x))
    pitch = math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
    return unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw)


def main():
    with open(os.environ["PL_LAYOUT"]) as f:
        layout = json.load(f)
    view = next(v for v in layout["views"] if v["id"] == os.environ.get("PL_VIEW", "glass"))
    hour, day = float(os.environ.get("PL_HOUR", 9.5)), int(os.environ.get("PL_DAY", 355))
    out = os.environ["PL_OUT"]
    w, h = (int(v) for v in os.environ.get("PL_SIZE", "714x888").split("x"))

    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    level.load_level("/Game/Spike/Space")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    def spawn(cls, location=None, rotation=None):
        location = location if location is not None else unreal.Vector(0, 0, 0)
        rotation = rotation if rotation is not None else unreal.Rotator(0, 0, 0)
        return actors.spawn_actor_from_class(cls, location, rotation)

    toward = sun_direction(hour, day)
    sun = spawn(unreal.DirectionalLight)
    origin = to_unreal((0, 0, 0))
    forward = to_unreal((-toward[0], -toward[1], -toward[2])) - origin
    sun.set_actor_rotation(look_rotation(forward), False)
    light = sun.get_component_by_class(unreal.DirectionalLightComponent)
    light.set_intensity(float(os.environ.get("PL_LUX", 75000)))
    light.set_editor_property("atmosphere_sun_light", True)
    light.set_editor_property("source_angle", 0.53)
    spawn(unreal.SkyAtmosphere)
    sky = spawn(unreal.SkyLight)
    sky_light = sky.get_component_by_class(unreal.SkyLightComponent)
    sky_light.set_editor_property("real_time_capture", True)
    sky_light.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)

    volume = spawn(unreal.PostProcessVolume)
    volume.set_editor_property("unbound", True)
    settings = volume.get_editor_property("settings")
    settings.set_editor_property("override_auto_exposure_method", True)
    settings.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
    settings.set_editor_property("override_auto_exposure_bias", True)
    settings.set_editor_property("auto_exposure_bias", float(os.environ.get("PL_EV", 10)))
    volume.set_editor_property("settings", settings)

    eye, target = to_unreal(view["eye"]), to_unreal(view["target"])
    camera = spawn(unreal.CameraActor, eye, look_rotation(target - eye))
    cam = camera.get_component_by_class(unreal.CameraComponent)
    # The viewer's 60° vertical field of view, as Unreal's horizontal one for this aspect.
    cam.set_editor_property(
        "field_of_view", math.degrees(2 * math.atan(math.tan(math.radians(30)) * w / h))
    )
    cam.set_editor_property("aspect_ratio", w / h)
    cam.set_editor_property("constrain_aspect_ratio", True)

    unreal.AutomationLibrary.take_high_res_screenshot(w, h, out, camera)
    state = {"frames": 0}

    def tick(_dt):
        state["frames"] += 1
        if os.path.exists(out) or state["frames"] > 3000:
            print("PL wrote" if os.path.exists(out) else "PL gave up", out)
            unreal.unregister_slate_post_tick_callback(handle)
            unreal.SystemLibrary.quit_editor()

    handle = unreal.register_slate_post_tick_callback(tick)


main()
