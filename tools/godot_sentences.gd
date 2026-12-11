# What Godot's drafting.gd makes of tests/test_sentences.py's cases, printed as JSON:
#   Godot --headless --path godot --script ../tools/godot_sentences.gd -- '<cases>'
extends SceneTree

const Drafting = preload("res://drafting.gd")


func _initialize() -> void:
	var cases: Dictionary = JSON.parse_string(OS.get_cmdline_user_args()[0])
	var write := []
	for c in cases["write"]:
		write.append(Drafting.sentence(-1 if c[0] == null else int(c[0]), c[1], c[2], c[3], c[4] if c.size() > 4 else 1.0))
	var read := []
	for s in cases["read"]:
		var r := Drafting.parse_sentence(s)
		read.append(null if r.is_empty() else [null if r["window"] < 0 else r["window"], r["tiling"], r["angle"], r["palette"], r["scale"]])
	var keep := []
	var record := []
	for s in cases["keep"]:
		record = Drafting.kept(record, s)
		keep.append(record)
	print("PL sentences ", JSON.stringify({"write": write, "read": read, "keep": keep}))
	quit()
