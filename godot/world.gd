# The walkable scene (milestone 2.2): a core-exported space lit through its stained glass and
# by its baked probes, walked in first person. Options after `--`:
#
#   Godot --path godot -- [--space nasir-al-mulk] [--view glass] [--hour 9] [--day 172]
#       [--bake nasir-al-mulk] [--exposure 0]
#
# The day: [ and ] move the hour (15 minutes a press; hold to sweep), , and . the date (a
# day a press, Shift for a week), P plays the day. The sun, the glass and the baked light
# follow (Space.set_sun).
#
# For testing: --walk <seconds> walks forward that long, --play <seconds> plays the day that
# long, --shot <png> saves a frame and quits, --mute starts with the sound off (M toggles it; shots
# and recordings are silent), --clean shows only the time (for recordings).
# --quality high renders for a film rather than for play: supersampled 2× each way, sharper and
# softer shadows, ambient occlusion, a little bloom, a finer fog. --tour <file> plays a list of shots (godot/tours/), each a view, an hour and a camera move,
# captioned with the place and time, and quits at the end. --frames_dir <dir> records it: each
# frame drawn and saved here, so it works with the window hidden (Godot's --write-movie keeps
# the last image once macOS stops drawing a window that isn't visible). Use with --fixed-fps.
extends Node3D

const Space = preload("res://space.gd")
const Walker = preload("res://walker.gd")
const Sound = preload("res://sound.gd")

const HOURS_PER_SECOND := 1.0  # holding [ or ]
const DAYS_PER_SECOND := 10.0  # holding , or .
const PLAY_HOURS_PER_SECOND := 0.4  # P: a day in about half a minute
const MONTHS := ["January", "February", "March", "April", "May", "June", "July", "August",
	"September", "October", "November", "December"]
const MONTH_DAYS := [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

var args := {}
var walker: Camera3D
var frames := 0
var hour := 9.0
var day := 172.0
var playing := false
var played := 0.0  # seconds of --play so far
var sun: DirectionalLight3D
var lit := {}  # Space.light_through_glass's materials and bakes
var label: Label
var shown := ""  # the hour and day last given to the sun
var views := {}  # the layout's views by id
var tour := []  # --tour: the shots
var shot := -1  # the shot playing
var shot_time := 0.0
var caption := ""  # the place, before the time
var saved := 0  # --frames: frames written
var sound: Node  # the sources and footsteps (sound.gd)


func _ready() -> void:
	var argv := OS.get_cmdline_user_args()
	for i in range(argv.size()):
		if argv[i].begins_with("--"):
			var has_value := i + 1 < argv.size() and not argv[i + 1].begins_with("--")
			args[argv[i].substr(2)] = argv[i + 1] if has_value else "1"
	var assets := ProjectSettings.globalize_path("res://").path_join("../web/public/assets").simplify_path() + "/"
	var space: String = args.get("space", "nasir-al-mulk")
	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets + "persia/layouts/%s.json" % space))
	hour = float(args.get("hour", "9"))
	day = float(args.get("day", "172"))
	var toward_sun := Space.sun_direction(hour, int(day))

	var scene := Space.load_space(assets + "persia/spaces/%s.glb" % space)
	var bake: String = args.get("bake", space if FileAccess.file_exists(assets + "persia/bakes/%s.json" % space) else "")
	lit = Space.light_through_glass(scene, layout, toward_sun, assets, bake)
	add_child(scene)
	sun = Space.add_sky(self, toward_sun, float(args.get("exposure", "0")))
	if args.get("quality", "") == "high":
		_high_quality()
	playing = args.has("play")
	var hud := CanvasLayer.new()
	label = Label.new()
	label.position = Vector2(14, 10)
	label.add_theme_color_override("font_color", Color(0.96, 0.92, 0.84))
	label.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	hud.add_child(label)
	add_child(hud)
	_update_sun()

	walker = Walker.new()
	walker.fov = 60.0
	walker.near = 0.1
	add_child(walker)
	walker.setup(layout)
	for v in layout["views"]:
		views[v["id"]] = v
	# The view to start at: asked for, or the one the hub's gate leads to.
	var start: String = args.get("view", Engine.get_meta("start_view", "glass"))
	var view: Dictionary = views.get(start, layout["views"][0])
	# Or any camera: --eye x,y,z --target x,y,z (metres), for close-up checks.
	if args.has("eye") and args.has("target"):
		view = {"eye": _xyz(args["eye"]), "target": _xyz(args["target"])}
	walker.look_from(Space._v3(view["eye"]), Space._v3(view["target"]))
	walker.current = true
	# Sound: on for play; --mute (and recordings, shots) start it off. M toggles it.
	sound = Sound.new()
	add_child(sound)
	sound.setup(layout, assets, args.has("mute") or args.has("shot") or args.has("frames_dir"))
	if args.has("tour"):
		tour = JSON.parse_string(FileAccess.get_file_as_string(args["tour"]))["shots"]
		_start_shot(0)


func _unhandled_key_input(event: InputEvent) -> void:
	if not event.pressed or event.echo:
		return
	match event.keycode:
		KEY_BRACKETLEFT: hour -= 0.25
		KEY_BRACKETRIGHT: hour += 0.25
		KEY_COMMA: day -= 7.0 if event.shift_pressed else 1.0
		KEY_PERIOD: day += 7.0 if event.shift_pressed else 1.0
		KEY_P: playing = not playing


func _process(delta: float) -> void:
	frames += 1
	if not tour.is_empty():
		_play_tour(delta)
		if args.has("frames_dir"):
			_save_frame()
		return
	# Held keys sweep; P plays the day (from dawn again after dusk).
	var held := 0.0
	held += float(Input.is_key_pressed(KEY_BRACKETRIGHT)) - float(Input.is_key_pressed(KEY_BRACKETLEFT))
	if held != 0.0 and frames % 2 == 0:
		hour += held * HOURS_PER_SECOND * delta * 2.0
	var days := float(Input.is_key_pressed(KEY_PERIOD)) - float(Input.is_key_pressed(KEY_COMMA))
	if days != 0.0 and frames % 2 == 0:
		day += days * DAYS_PER_SECOND * delta * 2.0
	if playing:
		hour += PLAY_HOURS_PER_SECOND * delta
		if hour > 19.0:
			hour = 5.0
		played += delta
		if args.has("play") and played >= float(args["play"]):
			playing = false
	hour = clampf(hour, 4.0, 20.0)
	day = wrapf(day, 1.0, 366.0)
	_update_sun()
	if args.has("walk") and frames * delta < float(args["walk"]):
		walker.walk(1.0, 0.0, delta)
		walker._place()
	sound.walk_to(walker.feet)
	if args.has("shot") and frames == int(args.get("frames", "90")):
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(args["shot"])
		print("PL shot ", args["shot"], " at ", walker.feet, " ", label.text.get_slice("\n", 0))
		get_tree().quit()


# Give the sun, the glass and the bakes the current hour and date (only when they change).
func _update_sun() -> void:
	var key := "%.3f %d" % [hour, int(day)]
	if key == shown:
		return
	shown = key
	Space.set_sun(sun, lit["materials"], lit["bakes"], Space.sun_direction(hour, int(day)))
	var h := int(floor(hour))
	var m := int(round((hour - h) * 60.0)) % 60
	label.text = caption + "%d:%02d · %s" % [h, m, _date(int(day))]
	if not args.has("clean"):
		label.text += "\n[ ] hour   , . date   P play the day   click to look, WASD to walk   M sound"


static func _date(day_of_year: int) -> String:
	var d := day_of_year
	for i in range(12):
		if d <= MONTH_DAYS[i]:
			return "%d %s" % [d, MONTHS[i]]
		d -= MONTH_DAYS[i]
	return "31 December"


func _start_shot(i: int) -> void:
	shot = i
	shot_time = 0.0
	var s: Dictionary = tour[i]
	var view: Dictionary = views[s["view"]]
	walker.look_from(Space._v3(view["eye"]), Space._v3(view["target"]))
	walker._place()
	hour = float(s["hour"])
	day = float(s["day"])
	caption = "%s   " % s.get("name", view["name"])
	for child in get_children():  # eyes adapting: each shot its own exposure
		if child is WorldEnvironment:
			child.environment.tonemap_exposure = pow(2.0, float(s.get("exposure", args.get("exposure", "0"))))
	_update_sun()


# Advance the tour's shot: its walk or pan, and its sun; on to the next, or quit at the end.
func _play_tour(delta: float) -> void:
	var s: Dictionary = tour[shot]
	shot_time += delta
	if shot_time >= float(s["seconds"]):
		if shot + 1 < tour.size():
			_start_shot(shot + 1)
		else:
			get_tree().quit()
		return
	walker.yaw += deg_to_rad(float(s.get("pan", 0.0))) * delta
	walker.pitch += deg_to_rad(float(s.get("tilt", 0.0))) * delta
	walker.walk(float(s.get("walk", 0.0)), 0.0, delta)
	walker._place()
	hour += float(s.get("hours", 0.0)) / float(s["seconds"]) * delta
	_update_sun()


# Draw this frame now (whether or not the window can be seen) and save it as the next PNG.
func _save_frame() -> void:
	RenderingServer.force_draw(false)
	var image := get_viewport().get_texture().get_image()
	image.save_png(args["frames_dir"].path_join("frame%06d.png" % saved))
	saved += 1


# For recordings, where a frame may take as long as it likes.
func _high_quality() -> void:
	get_viewport().scaling_3d_scale = 2.0  # supersample: 2× each way, averaged down
	RenderingServer.directional_shadow_atlas_set_size(8192, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_ULTRA)
	RenderingServer.environment_set_volumetric_fog_volume_size(192, 192)
	sun.light_angular_distance = 0.53  # the sun's disc: shadow edges soften with distance
	for child in get_children():
		if child is WorldEnvironment:
			var env: Environment = child.environment
			env.ssao_enabled = true
			env.ssao_radius = 0.8
			env.ssao_intensity = 1.4
			env.glow_enabled = true
			env.glow_intensity = 0.35
			env.glow_bloom = 0.05
			env.glow_hdr_threshold = 1.2



func _xyz(text: String) -> Array:
	return Array(text.split(",")).map(func(s): return float(s))
