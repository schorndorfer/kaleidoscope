# Where Godot's lantern.gd says the ray from the flame leaves the lantern, for
# tests/test_lantern.py to hold to the core, printed as JSON after "PL lantern ":
#   Godot --headless --path godot --script ../tools/godot_lantern.gd -- <cases.json>
# (the cases as tools/web_lantern.mjs takes them: the asset's params, points in this frame, z south)
extends SceneTree

const Lantern = preload("res://lantern.gd")


func _initialize() -> void:
	var cases: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	var out := []
	for p in cases["points"]:
		var hit: Array = Lantern.glass_at(cases["params"], Vector3(p[0], p[1], p[2]))
		out.append(null if hit.is_empty() else hit)
	print("PL lantern ", JSON.stringify(out))
	quit()
