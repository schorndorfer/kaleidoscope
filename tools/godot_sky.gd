# Godot's sun and moon at the moments asked for, as JSON, for tests/test_renderer_skies.py:
#   Godot --headless --path godot --script ../tools/godot_sky.gd -- <moments, JSON>
extends SceneTree

const Space := preload("res://space.gd")
const Moon := preload("res://moon.gd")


func _initialize() -> void:
	var out := []
	for m in JSON.parse_string(OS.get_cmdline_user_args()[0]):
		var sun := Space.sun_direction(float(m["hour"]), int(m["day"]), float(m["place"]["latitude"]))
		var moon: Vector3 = Moon.seen_from(m["place"], int(m["year"]), float(m["day"]), float(m["hour"]))["dir"]
		out.append({"sun": [sun.x, sun.y, sun.z], "moon": [moon.x, moon.y, moon.z]})
	print("PL skies ", JSON.stringify(out))
	quit()
