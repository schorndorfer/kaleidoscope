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
# How brightly they burn (pl-co2): a level of their own each night, drawn from its date, which the
# player may turn down or up. As core/lamplight.py, exactly (tests/test_night.py).
const LOW := 0.7
const HIGH := 1.2
const BRIGHTEST := 2.0
const STEP := 0.1
const MASK := 0xFFFFFFFF

var lights: Array[OmniLight3D] = []
var materials: Array = []
var rooms: Array[int] = []  # the rooms they hang in: their places in the layout's list
var zones: Array[Vector4] = []  # and their boxes, for the bounced light: x0, x1, z0, z1
var player := -1.0  # the level the player has turned them to for this visit; -1: the night's own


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


## `dark`: 0 by day to 1 at night (moon.gd's `stars`); `level`: how brightly they burn (level_on).
func show_at(dark: float, level: float = 1.0) -> void:
	var lit := dark * level
	for light in lights:
		light.visible = lit > 0.0
		light.light_energy = ENERGY * lit
	for m in materials:
		m.set_shader_parameter("lamplight", Vector3(FLAME.r, FLAME.g, FLAME.b) * lit)
		m.set_shader_parameter("lamp_fill", FILL)


## How brightly they burn at this moment: as the player turned them, or the night's own level.
func level_on(day: float, hour: float) -> float:
	return player if player >= 0.0 else night_level(night_of(day, hour))


## One press of a key: down (way -1) or up (+1), from where they burn now.
func turn(way: int, day: float, hour: float) -> void:
	player = turned(level_on(day, hour), way)


## The night a moment belongs to, named by its evening's day: it runs from noon to noon.
static func night_of(day: float, hour: float) -> int:
	return int(floor(day)) - (1 if hour < 12.0 else 0)


## How brightly the lamps burn of themselves on this night, between LOW and HIGH.
static func night_level(night: int) -> float:
	return LOW + (HIGH - LOW) * float(_hash(night)) / 4294967296.0


## The level after one press down (way -1) or up (+1), from out to BRIGHTEST.
static func turned(level: float, way: int) -> float:
	return clampf(snappedf(level + way * STEP, 0.000001), 0.0, BRIGHTEST)


## A 32-bit integer hash (lowbias32, C. Wellons): neighbouring nights land far apart. GDScript's
## ints are 64-bit; masking after each step keeps the low 32 bits, as in Python and JavaScript.
static func _hash(n: int) -> int:
	var x := n & MASK
	x ^= x >> 16
	x = (x * 0x7FEB352D) & MASK
	x ^= x >> 15
	x = (x * 0x846CA68B) & MASK
	x ^= x >> 16
	return x
