# Render a view of a core-exported space in Godot, for the Godot spike (pl-s35.1).
#
#   Godot --path godot --script render.gd -- --glb <space.glb> --layout <layout.json> \
#       --view glass --hour 8 --day 172 --out /tmp/godot.png [--frames 120] [--bake <name>] [--exposure <stops>] [--fog <density>] [--native] [--fps]
#       [--hide <names>] [--nocast <names>] [--meshes]
#
# The glTF is loaded at runtime (no editor import), so the core's file is used as is; its
# axes are Godot's (y up, metres). The sun comes from the same low-precision formula as the
# viewer and Blender. Stained glass becomes a translucent material: whether Godot colours the
# sunlight through it is the first question.
extends SceneTree

const Space = preload("res://space.gd")
const Worlds = preload("res://worlds.gd")

var args := {}
var frames_left := 120
var out := ""
var timing := {}  # --fps: when the measured frames began, and how many


func _initialize() -> void:
	var argv := OS.get_cmdline_user_args()
	for i in range(0, argv.size()):
		if argv[i].begins_with("--"):
			var has_value := i + 1 < argv.size() and not argv[i + 1].begins_with("--")
			args[argv[i].substr(2)] = argv[i + 1] if has_value else "1"
	out = args.get("out", "/tmp/godot.png")
	frames_left = int(args.get("frames", "120"))

	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args["layout"]))
	# The space lies in <assets>/<world>/spaces/.
	var world_dir: String = args["glb"].get_base_dir().get_base_dir()
	var assets_dir := world_dir.get_base_dir() + "/"
	var world := Worlds.find(assets_dir, world_dir.get_file())
	if world.is_empty():
		quit(1)
		return
	var toward_sun := Space.sun_direction(
		float(args.get("hour", "8")), int(args.get("day", "172")), float(world["place"]["latitude"]))
	var scene := Space.load_space(args["glb"])
	if not args.has("native"):
		Space.fog_density = float(args.get("fog", "-1"))
		Space.light_through_glass(scene, layout, toward_sun, assets_dir, world["id"], args.get("bake", ""))
	root.add_child(scene)
	# For finding light leaks: --hide <names> hides the meshes whose names contain any of
	# them (comma-separated), --nocast <names> keeps them from casting shadows, --meshes lists them.
	for m in scene.find_children("*", "MeshInstance3D", true, false):
		if args.has("meshes"):
			print("PL mesh ", m.name)
		for key in ["hide", "nocast"]:
			for part in String(args.get(key, "")).split(",", false):
				if part in String(m.name):
					if key == "hide":
						m.visible = false
					else:
						m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var view: Dictionary = {}
	for v in layout["views"]:
		if v["id"] == args.get("view", "glass"):
			view = v
	Space.add_sky(root, toward_sun, float(args.get("exposure", "0")))

	var camera := Camera3D.new()
	camera.fov = 60.0  # vertical, as the viewer's
	camera.near = 0.1
	root.add_child(camera)
	var eye := Vector3(view["eye"][0], view["eye"][1], view["eye"][2])
	var target := Vector3(view["target"][0], view["target"][1], view["target"][2])
	camera.look_at_from_position(eye, target, Vector3.UP)
	camera.current = true
	if args.has("fps"):  # measure: unlocked frame rate, at a size given as WxH
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		Engine.max_fps = 0
		var size: PackedStringArray = args.get("size", "1180x888").split("x")
		DisplayServer.window_set_size(Vector2i(int(size[0]), int(size[1])))
	process_frame.connect(_tick)


func _tick() -> void:
	frames_left -= 1
	if args.has("fps") and frames_left == int(args.get("frames", "120")) / 2:
		timing = {"start": Time.get_ticks_usec(), "frames": frames_left}  # after a warm-up
	if frames_left > 0:
		return
	if args.has("fps"):
		var ms: float = (Time.get_ticks_usec() - int(timing["start"])) / 1000.0 / int(timing["frames"])
		print("PL frame %.2f ms (%.0f fps) at %s" % [ms, 1000.0 / ms, root.get_viewport().get_visible_rect().size])
	process_frame.disconnect(_tick)
	await RenderingServer.frame_post_draw
	var image := root.get_viewport().get_texture().get_image()
	image.save_png(out)
	print("PL wrote ", out, " ", image.get_size())
	quit()
