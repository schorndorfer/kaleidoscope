# The walkable scene (milestone 2.2): a core-exported space lit through its stained glass and
# by its baked probes, walked in first person. Options after `--`:
#
#   Godot --path godot -- [--space nasir-al-mulk] [--view glass] [--hour 9] [--day 172]
#       [--bake nasir-al-mulk] [--exposure 0]
#
# For testing: --walk <seconds> walks forward that long, --shot <png> saves a frame and quits.
extends Node3D

const Space = preload("res://space.gd")
const Walker = preload("res://walker.gd")

var args := {}
var walker: Camera3D
var frames := 0


func _ready() -> void:
	var argv := OS.get_cmdline_user_args()
	for i in range(argv.size()):
		if argv[i].begins_with("--"):
			var has_value := i + 1 < argv.size() and not argv[i + 1].begins_with("--")
			args[argv[i].substr(2)] = argv[i + 1] if has_value else "1"
	var assets := ProjectSettings.globalize_path("res://").path_join("../web/public/assets").simplify_path() + "/"
	var space: String = args.get("space", "nasir-al-mulk")
	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets + "persia/layouts/%s.json" % space))
	var toward_sun := Space.sun_direction(float(args.get("hour", "9")), int(args.get("day", "172")))

	var scene := Space.load_space(assets + "persia/spaces/%s.glb" % space)
	var bake: String = args.get("bake", space if FileAccess.file_exists(assets + "persia/bakes/%s.json" % space) else "")
	Space.light_through_glass(scene, layout, toward_sun, assets, bake)
	add_child(scene)
	Space.add_sky(self, toward_sun, float(args.get("exposure", "0")))

	walker = Walker.new()
	walker.fov = 60.0
	walker.near = 0.1
	add_child(walker)
	walker.setup(layout)
	var view: Dictionary = layout["views"][0]
	for v in layout["views"]:
		if v["id"] == args.get("view", "glass"):
			view = v
	walker.look_from(Space._v3(view["eye"]), Space._v3(view["target"]))
	walker.current = true


func _process(delta: float) -> void:
	frames += 1
	if args.has("walk") and frames * delta < float(args["walk"]):
		walker.walk(1.0, 0.0, delta)
		walker._place()
	if args.has("shot") and frames == int(args.get("frames", "90")):
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(args["shot"])
		print("PL shot ", args["shot"], " at ", walker.feet)
		get_tree().quit()
