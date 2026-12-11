# What Godot's resonance.gd traces, for tests/test_resonance.py to hold to the core, printed as
# JSON after "PL resonance ":
#   Godot --headless --path godot --script ../tools/godot_resonance.gd -- <cases.json> [--assets <dir>]
# (the cases as tools/web_resonance.mjs takes them: points in the renderers' frame, z south)
extends SceneTree

const Resonance = preload("res://resonance.gd")
const Space = preload("res://space.gd")
const Worlds = preload("res://worlds.gd")


func _initialize() -> void:
	var cases: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	var assets := Worlds.assets_dir()
	var by_id := {}
	for a in Worlds.entries(assets, "persia"):
		by_id[a["id"]] = a
	if not by_id.has("hall-window"):
		push_error("no hall-window asset in " + assets)
		quit(1)
		return
	var window: Dictionary = by_id["hall-window"]
	var hall := Resonance.hall(
		JSON.parse_string(FileAccess.get_file_as_string(assets + by_id["nasir-al-mulk"]["path"])),
		window["params"],
		Image.load_from_file(assets + window["mask"]),
		Image.load_from_file(assets + window["path"]),
		Image.load_from_file(assets + window["head"]),
		JSON.parse_string(FileAccess.get_file_as_string(assets + by_id["drafting-data"]["path"])),
		float(cases["latitude"]),
	)
	var heads := {}
	for k in hall["strips"].size():
		heads[k] = true
	var said: String = cases["record"][-1]
	var traced := []
	for c in cases["cases"]:
		var sun := Space.sun_direction(float(c[1]), int(c[0]), float(cases["latitude"]))
		var t := Resonance.through_glass(hall, sun, Vector3(c[2][0], c[2][1], c[2][2]), heads)
		if t.is_empty():
			traced.append(null)
			continue
		var star := Resonance.star_at(hall, said, Vector2(t[1], t[2]))
		var centre = null if star.is_empty() else [star["centre"].x, star["centre"].y]
		traced.append([t[0], t[1], t[2], centre, null if star.is_empty() else star["points"]])
	var answers := []
	for a in cases["answers"]:
		answers.append(Resonance.niche_answers(hall, a[0], float(a[1]), float(a[2])))
	print("PL resonance ", JSON.stringify({"traced": traced, "answers": answers}))
	quit()
