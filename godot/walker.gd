# First-person walking, as the web viewer's (web/src/walker.ts): the eye at 1.6 m above the
# floor, a slow museum pace (Shift to hurry), collision as a 2D test against the layout's
# walkable area (the core computes it: rooms shrunk from their walls, passages through doors,
# columns and pools cut out), and the floor's height from its room (levels, the stair).
#
# Click to look (the mouse is captured), Esc to let go; WASD or the arrow keys to walk.
extends Camera3D

const EYE_HEIGHT := 1.6
const WALK_SPEED := 1.6  # m/s
const RUN_FACTOR := 2.2
const LOOK_SPEED := 0.0025  # radians per pixel

var yaw := 0.0  # 0 looks toward -z, increasing turns left
var pitch := 0.0
var feet := Vector3.ZERO  # where you stand: x, floor height, z
var walkable: Array = []  # [{outer: PackedVector2Array, holes: [PackedVector2Array]}]
var rooms: Array = []  # the layout's rooms, for the floor's height


func setup(layout: Dictionary) -> void:
	rooms = layout["rooms"]
	walkable = []
	for w in layout["walkable"]:
		var holes := []
		for h in w["holes"]:
			holes.append(_ring(h))
		walkable.append({"outer": _ring(w["outer"]), "holes": holes})


# Stand at `eye` (its height ignored: the floor decides) and look toward `target`.
func look_from(eye: Vector3, target: Vector3) -> void:
	feet = Vector3(eye.x, floor_at(eye.x, eye.z), eye.z)
	var d := target - eye
	yaw = atan2(-d.x, -d.z)
	pitch = atan2(d.y, Vector2(d.x, d.z).length())
	_place()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		yaw -= event.relative.x * LOOK_SPEED
		pitch = clampf(pitch - event.relative.y * LOOK_SPEED, -1.45, 1.45)


func _process(delta: float) -> void:
	var ahead := float(Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP))
	ahead -= float(Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN))
	var side := float(Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT))
	side -= float(Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT))
	walk(ahead, side, delta, Input.is_key_pressed(KEY_SHIFT))
	_place()


# Move `ahead` (forward, -1 back) and `side` (right, -1 left) for `delta` seconds, sliding
# along the edge of the walkable area as the web's walker does.
func walk(ahead: float, side: float, delta: float, hurry: bool = false) -> void:
	if ahead == 0.0 and side == 0.0:
		return
	var speed := WALK_SPEED * (RUN_FACTOR if hurry else 1.0)
	var forward := Vector2(-sin(yaw), -cos(yaw))
	var right := Vector2(cos(yaw), -sin(yaw))
	# Full speed for keys (±1); fractions (a tour's slow walk) slower. Diagonals no faster.
	var dir := forward * ahead + right * side
	if dir.length() > 1.0:
		dir = dir.normalized()
	var step := dir * speed * delta
	var x := feet.x
	var z := feet.z
	if inside(x + step.x, z + step.y):
		x += step.x; z += step.y
	elif inside(x + step.x, z):
		x += step.x
	elif inside(x, z + step.y):
		z += step.y
	feet = Vector3(x, floor_at(x, z), z)


func inside(x: float, z: float) -> bool:
	var p := Vector2(x, z)
	for w in walkable:
		if Geometry2D.is_point_in_polygon(p, w["outer"]):
			var in_hole := false
			for h in w["holes"]:
				in_hole = in_hole or Geometry2D.is_point_in_polygon(p, h)
			if not in_hole:
				return true
	return false


# The walking surface's height at (x, z): its room's floor, or its stair (0 outside rooms).
func floor_at(x: float, z: float) -> float:
	var p := Vector2(x, z)
	for r in rooms:
		if Geometry2D.is_point_in_polygon(p, _ring(r["floor"])):
			var level := float(r.get("level", 0.0))
			if not r.has("stair"):
				return level
			var s: Dictionary = r["stair"]
			var along: float = (x - s["foot"][0]) * s["dir"][0] + (z - s["foot"][1]) * s["dir"][1]
			var t := clampf((along - s["landing"]) / (s["length"] - 2.0 * s["landing"]), 0.0, 1.0)
			return level + float(s["rise"]) * t
	return 0.0


func _place() -> void:
	position = feet + Vector3(0, EYE_HEIGHT, 0)
	rotation = Vector3(pitch, yaw, 0)


static func _ring(points: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for pt in points:
		out.append(Vector2(pt[0], pt[1]))
	return out
