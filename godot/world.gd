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
# long, --shot <png> saves a frame and quits.
extends Node3D

const Space = preload("res://space.gd")
const Walker = preload("res://walker.gd")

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
var sun: DirectionalLight3D
var lit := {}  # Space.light_through_glass's materials and bakes
var label: Label
var shown := ""  # the hour and day last given to the sun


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
	var view: Dictionary = layout["views"][0]
	for v in layout["views"]:
		if v["id"] == args.get("view", "glass"):
			view = v
	walker.look_from(Space._v3(view["eye"]), Space._v3(view["target"]))
	walker.current = true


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
		if args.has("play") and frames * delta > float(args["play"]):
			playing = false
	hour = clampf(hour, 4.0, 20.0)
	day = wrapf(day, 1.0, 366.0)
	_update_sun()
	if args.has("walk") and frames * delta < float(args["walk"]):
		walker.walk(1.0, 0.0, delta)
		walker._place()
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
	label.text = "%d:%02d · %s\n[ ] hour   , . date   P play the day   click to look, WASD to walk" % [h, m, _date(int(day))]


static func _date(day_of_year: int) -> String:
	var d := day_of_year
	for i in range(12):
		if d <= MONTH_DAYS[i]:
			return "%d %s" % [d, MONTHS[i]]
		d -= MONTH_DAYS[i]
	return "31 December"

