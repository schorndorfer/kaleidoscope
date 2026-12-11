# The exposure Godot's eyes settle to, for tests/test_godot_eyes.py:
#   Godot --headless --path godot --script ../tools/godot_eyes.gd -- <{layout, gazes}, JSON>
# Each gaze is [x, z, yaw, pitch], in degrees.
extends SceneTree

const Eyes := preload("res://eyes.gd")


func _initialize() -> void:
	var asked: Dictionary = JSON.parse_string(OS.get_cmdline_user_args()[0])
	var eyes := Eyes.new(asked["zones"], asked["walkable"])
	eyes.lamplit = asked["lamps"]
	eyes.dark = asked["dark"]
	eyes.level = asked.get("level", 1.0)
	var out := []
	for g in asked["gazes"]:
		out.append(eyes.target(Vector2(g[0], g[1]), deg_to_rad(g[2]), deg_to_rad(g[3])))
	print("PL eyes ", JSON.stringify(out))
	quit()
