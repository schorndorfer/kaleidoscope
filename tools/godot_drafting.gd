# Sets one east window at the drafting table and saves the east glass before and after, for
# tests/test_godot_drafting_windows.py (the scene's own arguments after the --, then the two
# PNGs' paths as --before and --after):
#   Godot --path godot --fixed-fps 30 --script ../tools/godot_drafting.gd -- --mute --before a.png --after b.png
# (not headless: the glass is drawn in a viewport, and a headless Godot draws nothing)
extends SceneTree

var scene: Node
var count := 0
var args := {}


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	for i in range(a.size() - 1):
		if a[i] in ["--before", "--after", "--restored"]:
			args[a[i].trim_prefix("--")] = a[i + 1]
	scene = (load("res://main.tscn") as PackedScene).instantiate()
	root.add_child(scene)


func _process(_delta: float) -> bool:
	count += 1
	if count == 3:
		_run()
	return false


func _glass() -> Image:
	var mat: ShaderMaterial = scene.drafting._windows["glass"]
	return (mat.get_shader_parameter("glass") as Texture2D).get_image()


func _run() -> void:
	if args.has("restored"):  # the glass once the kept windows are set again
		while scene.drafting.restoring or scene.drafting.record_path == "":
			await process_frame
		var restored := _glass()
		restored.clear_mipmaps()
		restored.save_png(args["restored"])
		quit()
		return
	var before := _glass()
	before.decompress()
	before.clear_mipmaps()
	before.save_png(args["before"])
	scene.drafting.choose("6.6.6", 30.0, "Kashan")
	await scene.drafting.set_in_windows(2)  # the 3rd from the north
	var after := _glass()
	after.clear_mipmaps()
	after.save_png(args["after"])
	print("PL drafting strips ", JSON.stringify(scene.drafting._windows["strips"]))
	quit()
