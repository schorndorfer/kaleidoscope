# Sets one east window at the drafting table and saves the east glass before and after, for
# tests/test_godot_drafting_windows.py (the scene's own arguments after the --, then the two
# PNGs' paths as --before and --after):
#   Godot --path godot --fixed-fps 30 --script ../tools/godot_drafting.gd -- --mute --before a.png --after b.png
# (not headless: the glass is drawn in a viewport, and a headless Godot draws nothing)
# The niche (pl-0z9.4): --niche_seconds <s> runs the scene that long (at --fixed-fps), then prints
# what was found, the moments played and those that wrote the couplet after "PL niche "; --niche_set_at <s>:<sentence> sets a
# window then; --niche_shots <dir> saves a frame each second (niche-NN.png), to show the moment.
# The lantern (pl-0z9.10): --lantern <"tiling,palette;..." or -> draws those at the table and
# prints what the lantern and the board show after "PL lantern ".
extends SceneTree

var scene: Node
var count := 0
var args := {}


func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	for i in range(a.size() - 1):
		if a[i] in ["--before", "--after", "--restored", "--niche_seconds", "--niche_set_at", "--niche_shots", "--lantern"]:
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


## The lantern (pl-0z9.10): once the scene has started, and the record kept is set again if one
## is named, draw each of --lantern's "tiling,palette;..." ("-": none) at the table, then print
## what the lantern and the board show after "PL lantern ".
func _lantern() -> void:
	var table: Node = scene.drafting
	while table.restoring or (OS.get_cmdline_user_args().has("--windows_record") and table.drawn_path == ""):
		await process_frame
	for i in 30:  # --glass sets its windows over a few frames
		await process_frame
	var choices := String(args["lantern"])
	for c in ([] if choices == "-" else Array(choices.split(";"))):
		var p: PackedStringArray = String(c).split(",")
		var angle: float = table.data["tilings"][p[0]]["default_angle"] if table.data["tilings"].has(p[0]) else 0.0
		table.choose(p[0], angle, p[1] if p.size() > 1 else "")
	for i in 10:
		await process_frame
	var glass: Texture2D = scene.lantern.glass
	print("PL lantern ", JSON.stringify({
		"lantern": table.drawn_name(table.lantern_design),
		"board": table.drawn_name(table.design),
		"glass": [glass.get_width(), glass.get_height()],
	}))
	quit()


func _run() -> void:
	if args.has("lantern"):
		await _lantern()
		return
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
