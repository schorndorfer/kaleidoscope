# The lamps a space hangs in its rooms (the layout's "lamps"; pl-7n6), lit after dark: a warm
# light with shadows at each flame, its bowl glowing, the haze round it lit, and a little light
# bounced about the room (the bakes hold only the sun's and the sky's).
extends Node3D

const FLAME := Color(1.0, 0.62, 0.3)  # an oil flame, linear, as the night's eyes take it
const ENERGY := 0.11  # against the sun's 5/PI, seen by the night's wider eyes (moon.gd)
const REACH := 9.0  # m
const FILL := 0.0018  # the bounced light, as radiance on a white surface
const HAZE := 0.25  # its light in the air, against its light on surfaces
const BOWL := 0.16  # the bowl's glow

var lights: Array[OmniLight3D] = []
var materials: Array = []
var rooms: Array[int] = []  # the rooms they hang in: their places in the layout's list
var zones: Array[Vector4] = []  # and their boxes, for the bounced light: x0, x1, z0, z1


## `lit_materials`: the space's surfaces and air (Space.light_through_glass); `boxes`: each room's
## box on the ground, its niches included (world.gd daylight_zones).
func build(layout: Dictionary, scene: Node3D, lit_materials: Array, boxes: Array) -> void:
	var lamps: Array = layout.get("lamps", [])
	if lamps.is_empty():
		return
	materials = lit_materials
	for l in lamps:
		var light := OmniLight3D.new()
		light.position = Vector3(l["flame"][0], l["flame"][1], l["flame"][2])
		light.light_color = FLAME.linear_to_srgb()
		light.omni_range = REACH
		light.omni_attenuation = 2.0
		light.light_volumetric_fog_energy = HAZE
		light.light_specular = 0.0
		light.shadow_enabled = true
		light.shadow_bias = 0.03
		light.visible = false
		add_child(light)
		lights.append(light)
	for i in range(boxes.size()):
		if lamps.any(func(l: Dictionary) -> bool: return l["room"] == layout["rooms"][i]["id"]):
			rooms.append(i)
			zones.append(Vector4(boxes[i][0], boxes[i][1], boxes[i][2], boxes[i][3]))
	for m in materials:
		m.set_shader_parameter("lamp_rooms", zones.size())
		m.set_shader_parameter("lamp_zone", zones)
	# The flame burns inside its bowl, which would shut its light in: it casts no shadow.
	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		if not (String(mesh.name) + String(mesh.get_parent().name)).contains("hanging-lamp"):
			continue
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for s in range(mesh.mesh.get_surface_count()):
			mesh.get_surface_override_material(s).set_shader_parameter("lamp_bowl", BOWL)


## `dark`: 0 by day to 1 at night (moon.gd's `stars`).
func show_at(dark: float) -> void:
	for light in lights:
		light.visible = dark > 0.0
		light.light_energy = ENERGY * dark
	for m in materials:
		m.set_shader_parameter("lamplight", Vector3(FLAME.r, FLAME.g, FLAME.b) * dark)
		m.set_shader_parameter("lamp_fill", FILL)
