# Sets one east window at the drafting table and saves the east glass before and after, for
# tests/test_godot_drafting_windows.py (the scene's own arguments after the --, then the two
# PNGs' paths as --before and --after):
#   Godot --path godot --fixed-fps 30 --script ../tools/godot_drafting.gd -- --mute --before a.png --after b.png
# (not headless: the glass is drawn in a viewport, and a headless Godot draws nothing)
# The niche (pl-0z9.4): --niche_seconds <s> runs the scene that long (at --fixed-fps), then prints
# what was found, the moments played and those that wrote the couplet after "PL niche "; --niche_set_at <s>:<sentence> sets a
# window then; --niche_shots <dir> saves a frame each second (niche-NN.png), to show the moment.
extends SceneTree

var scene: Node
var count := 0
var args := {}


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	for i in range(a.size() - 1):
		if a[i] in ["--before", "--after", "--restored", "--niche_seconds", "--niche_set_at", "--niche_shots"]:
			args[a[i].trim_prefix("--")] = a[i + 1]
	scene = (load("res://main.tscn") as PackedScene).instantiate()
	root.add_child(scene)


func _process(_delta: float) -> bool:
	count += 1
	if count == 3:
		_run()
	return false


func _niche() -> void:
	var fps := 30.0  # --fixed-fps 30, as the tests run it: a frame is 1/30 s of the scene's time
	var frames := int(float(args["niche_seconds"]) * fps)
	var set_at := -1
	var said := ""
	if args.has("niche_set_at"):
		var parts := String(args["niche_set_at"]).split(":", true, 1)
		set_at = int(float(parts[0]) * fps)
		said = parts[1]
	for f in range(frames):
		await process_frame
		if f == set_at:
			scene.drafting.set_sentences(PackedStringArray([said]))
		if args.has("niche_shots") and f % int(fps) == 0:
			# Drawn now, as world.gd's --frames_dir: macOS stops drawing a window it can't see,
			# and the viewport would hand back a stale frame.
			RenderingServer.force_draw(false)
			var image := root.get_texture().get_image()
			image.save_png(String(args["niche_shots"]).path_join("niche-%02d.png" % (f / int(fps))))
	print("PL niche ", JSON.stringify({"found": scene.found, "moments": scene.moments, "written": scene.written}))
	quit()


func _glass() -> Image:
	var mat: ShaderMaterial = scene.drafting._windows["glass"]
	return (mat.get_shader_parameter("glass") as Texture2D).get_image()


func _run() -> void:
	if args.has("niche_seconds"):
		await _niche()
		return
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
