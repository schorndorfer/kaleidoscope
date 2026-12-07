# The bird's-eye view (pl-s35.9): a camera above the whole complex, looking down at it, with
# the roofs cut away so you see into the rooms and how they connect, the hammam's too, 3 m
# under ground.
#
# Drag to turn round the centre and tilt, the wheel (or Q and E) to come nearer or go
# further, WASD or the arrow keys to move the centre. world.gd switches to it (V) and back.
#
# The cutaway: aloft, the roofs (flat ceilings, vaults, domes) and the glass set in them (the
# hammam's eyes) are taken off, and the sun comes into the rooms, so you can see them. L keeps
# the roofs' shadows instead (the roofs still undrawn): the rooms lit as they are under them,
# by the glass and the eyes, but dim seen from up here. The stair's ceiling stays: its steps
# are in the same mesh.
extends Camera3D

const ORBIT_SPEED := 0.005  # radians per pixel dragged
const PAN_SPEED := 0.6  # the distance's share, per second
const ZOOM_STEP := 1.12
const ROOFS := ["dome-chamber", "dome-chamber_dome", "hammam-sarbineh-dome",
	"hammam-vaults", "muqarnas-iwan", "muqarnas-iwan_vault"]
const ROOF_GLASS := ["hammam-oculi", "hammam-sarbineh-oculus"]

var center := Vector3.ZERO  # what the camera turns round, on the ground
var yaw := 0.7  # round the centre; 0 looks toward -z
var pitch := 0.8  # down from level, radians
var distance := 70.0
var span := 70.0  # the complex's size, for the limits
var roofs: Array[MeshInstance3D] = []
var roof_glass: Array[MeshInstance3D] = []
var cut := false
var roof_shadows := false  # L: the roofs' shadows kept


func setup(layout: Dictionary, scene: Node3D) -> void:
	var lo := Vector2(INF, INF)
	var hi := Vector2(-INF, -INF)
	for room in layout["rooms"]:
		for p in room["floor"]:
			lo = Vector2(minf(lo.x, p[0]), minf(lo.y, p[1]))
			hi = Vector2(maxf(hi.x, p[0]), maxf(hi.y, p[1]))
	center = Vector3((lo.x + hi.x) / 2.0, 0.0, (lo.y + hi.y) / 2.0)
	span = (hi - lo).length()
	distance = span * 1.1
	near = 0.5
	fov = 50.0
	for m in scene.find_children("*", "MeshInstance3D", true, false):
		var name := String(m.name)
		if name in ROOF_GLASS:
			roof_glass.append(m)
		elif name.ends_with("_ceiling") or name.begins_with("glass-hall-vaults") or name in ROOFS:
			roofs.append(m)
	print("PL aerial: %d roofs cut away, centre %s, span %.0f m" % [roofs.size(), center, span])
	_place()


# Roofs off or back on; off, with their shadows or without (roof_shadows).
func cutaway(on: bool) -> void:
	cut = on
	for r in roofs:
		r.visible = not on or roof_shadows
		r.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if on \
			else GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED
	for g in roof_glass:
		g.visible = not on


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and event.button_mask & (MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_RIGHT):
		yaw -= event.relative.x * ORBIT_SPEED
		pitch = clampf(pitch + event.relative.y * ORBIT_SPEED, 0.1, 1.5)
	elif event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_L:
		roof_shadows = not roof_shadows
		cutaway(cut)
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom(1.0 / ZOOM_STEP)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom(ZOOM_STEP)


func _process(delta: float) -> void:
	var ahead := float(Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP))
	ahead -= float(Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN))
	var side := float(Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT))
	side -= float(Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT))
	var step := distance * PAN_SPEED * delta
	center += Vector3(-sin(yaw), 0.0, -cos(yaw)) * ahead * step + Vector3(cos(yaw), 0.0, -sin(yaw)) * side * step
	var zoom := float(Input.is_key_pressed(KEY_E)) - float(Input.is_key_pressed(KEY_Q))
	if zoom != 0.0:
		_zoom(pow(ZOOM_STEP, -zoom * delta * 8.0))
	_place()


func _zoom(factor: float) -> void:
	distance = clampf(distance * factor, 5.0, span * 3.0)


func _place() -> void:
	var back := Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch))
	look_at_from_position(center + back * distance, center, Vector3.UP)
