# The Book's ghazals, for tests/test_godot_drafting_windows.py: builds the hub's Book with what's
# been found and prints its ghazals' numbers after "PL book ":
#   Godot --path godot --resolution 320x180 --script ../tools/godot_book.gd -- --found_record <file>
# (not headless: the pages are drawn in viewports, and a headless Godot draws nothing)
extends SceneTree

const Worlds = preload("res://worlds.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var a := OS.get_cmdline_user_args()
	var found: Variant = JSON.parse_string(FileAccess.get_file_as_string(a[a.find("--found_record") + 1]))
	var book: Node3D = (load("res://book.gd") as GDScript).new()
	book.found = found if found is Array else []
	root.add_child(book)
	var blank := ImageTexture.create_from_image(Image.create(1, 1, false, Image.FORMAT_RGBA8))
	var lamp := {
		"lamp_position": Vector3(0, 1.5, 0), "shade_radius": 0.2, "shade_height": 0.3,
		"shade_glass": blank, "shade_turn": 0.0,
	}
	var assets := Worlds.assets_dir()
	for e in Worlds.manifest(assets)["assets"]:
		if e["kind"] == "book-layout":
			await book.build(assets + String(e["path"]).get_base_dir() + "/", lamp)
	print("PL book ", JSON.stringify(book.ghazals()))
	quit()
