# The walkable scene (milestone 2.2): a core-exported space lit through its stained glass and
# by its baked probes, walked in first person. Options after `--`:
#
#   Godot --path godot -- [--world <id>] [--space <layout>] [--view <id>] [--hour 9] [--day 172]
#       [--year 1876] [--bake <name>] [--exposure 0]
#
# The world is the first in the manifest unless asked for, and opens where and when it says it
# starts (core/world.py Start); its place and year set the sun and moon.
#
# The day: [ and ] move the hour (15 minutes a press; hold to sweep), , and . the date (a
# day a press, Shift for a week), P plays the day. The sun, the glass and the baked light
# follow (Space.set_sun); the hour runs on through the night, under the moon of --year
# (the world's own by default). V rises to a bird's-eye view of the whole complex with its roofs
# cut away (aerial.gd), and back down to where you were walking; --view aerial starts there.
#
# The drafting table in the Glass Hall (drafting.gd): E near it opens it, to draw star patterns
# and set them in the east windows; --drafting <tiling>[,angle[,palette]] opens it at the
# start (--drafting_t <0-1> holds that moment of the drawing, --drafting_set sets it in the
# windows; --glass <sentence>[,...] sets windows as at the table, e.g. east-3:6.6.6:30:Kashan;
# the windows you set are kept in user://windows/, or in --windows_record <file>).
# When a whole eight-pointed star of their light sits centred in the hall's niche, the hall
# answers (pl-0z9.4, moment.gd): what was found is kept for the hub's Book in user://found/, or
# beside --windows_record's file as <file>.found.json; --found check answers without the light.
#
# For testing: --walk <seconds> walks forward that long, --play <seconds> plays the day that
# long, --shot <png> saves a frame and quits, --mute starts with the sound off (M toggles it; shots
# and recordings are silent), --clean shows only the time (for recordings).
# --quality high renders for a film rather than for play: supersampled 2× each way, sharper and
# softer shadows, ambient occlusion, a little bloom, a finer fog. --tour <file> plays a list of shots (godot/tours/), each a view, an hour and a camera move,
# captioned with the place and time, and quits at the end. --frames_dir <dir> records it: each
# frame drawn and saved here, so it works with the window hidden (Godot's --write-movie keeps
# the last image once macOS stops drawing a window that isn't visible). Use with --fixed-fps.
#
# Eyes adapt: the exposure eases toward the room you're in (1/√ of its daylight factor, as in
# the web viewer) or a brighter one you're looking into (eyes.gd), faster to bright, slower to
# dark, on 2^--exposure, through a filmic
# curve (--tonemap filmic, aces or agx). --linear holds it fixed and untoned, as render.gd does, for comparing light with
# Cycles; a tour keeps that too, each shot with its own exposure.
extends Node3D

const Space = preload("res://space.gd")
const Walker = preload("res://walker.gd")
const Sound = preload("res://sound.gd")
const Aerial = preload("res://aerial.gd")
const Drafting = preload("res://drafting.gd")
const Moon = preload("res://moon.gd")
const Stars = preload("res://stars.gd")
const Worlds = preload("res://worlds.gd")
const Resonance = preload("res://resonance.gd")
const Moment = preload("res://moment.gd")

const HOURS_PER_SECOND := 1.0  # holding [ or ]
const DAYS_PER_SECOND := 10.0  # holding , or .
const PLAY_HOURS_PER_SECOND := 0.4  # P: a day in about half a minute
const MONTHS := ["January", "February", "March", "April", "May", "June", "July", "August",
	"September", "October", "November", "December"]
const MONTH_DAYS := [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

var args := {}
var walker: Camera3D
var aerial: Camera3D  # the bird's-eye view (V)
var aloft := false
var film: SubViewport  # --film_size: the frames drawn offscreen at the film's size
var film_camera: Camera3D
var drafting: Node3D  # the drafting table in the Glass Hall (E near it)
var frames := 0
var world := {}  # the manifest's: its place, year and start
var hour := 12.0
var day := 1.0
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
var mirror: WaterMirror  # the water's mirror and ripples (water.gd)
var env: Environment
var eyes: RefCounted  # what they settle to (eyes.gd)
var adapt := false
var eye := 1.0  # the eyes' exposure, before 2^--exposure
var clouds: Node  # the cloud field's driver (clouds.gd, pl-2rl.1)
var year := 0  # the world's, or --year: the moon's (pl-2rl.3); the sun's clock has none
var moon_light: DirectionalLight3D
var lamps: Node3D  # the rooms' own, after dark (lamps.gd)
var lantern: Node3D  # the drafting table's, day and night (lantern.gd, pl-0z9.10)
var stars: Node3D  # over the courts by night (pl-df8)
var night_eyes := 1.0  # how much further the eyes open at night (moon.gd)
var moon_phase := ""  # for the caption
# The first resonance (pl-0z9.4): every few seconds, or at once when a window is set, the watch
# asks whether the niche answers the windows set (resonance.gd, the core's light test). When it
# does, what was found is kept for the Book, and the moment plays (moment.gd), one at a time.
# --found check lets it answer without the light, for tests.
const WATCH_EVERY := 3.0  # s
const SWELL := 0.15  # how much the clear sun swells in the moment
var watch: RefCounted  # Resonance.NicheWatch
var watch_clock := 0.0
var watch_due := false
var moment: CanvasLayer  # moment.gd
var moment_clock := 0.0
var couplet := {}  # the found ghazal's first couplet and Bell's first stanza
var setar_path := ""
var niche_voice := Vector3.ZERO  # where the setar sounds from
var swell_now := 0.0  # how far the light has swelled, 0 to 1
var swell_by := 0.0  # and by how much the sun swells (0 while a cloud drifts off it instead)
var found: Array = []  # what's been found here: "niche"
var found_path := ""  # where it's kept ("" keeps nothing)
var moments := 0  # the moments played this visit
# Out of the room the niche opens from, the moment is the light and a far setar (it sounds from
# the niche); the couplet is for one who's there (owner, 11 Dec 2026).
var niche_room := ""
var written := 0  # the moments this visit that wrote the couplet
# The filmic curve's key, a stop over the web's: the curve's toe darkens what's dim, and a
# winter morning in the Glass Hall (light ~0.3% of white) read black at 1.
const KEY := 2.0
const LAMPLIGHT := 0.14  # the glass from the court at night, its rooms lit within, as the web's
const STARS := 3.0  # the stars' brightness over the courts, against the hub's


func _ready() -> void:
	var argv := OS.get_cmdline_user_args()
	for i in range(argv.size()):
		if argv[i].begins_with("--"):
			var has_value := i + 1 < argv.size() and not argv[i + 1].begins_with("--")
			args[argv[i].substr(2)] = argv[i + 1] if has_value else "1"
	var assets := Worlds.assets_dir()
	# The world asked for, or the one the hub's gate leads to, or the first.
	world = Worlds.find(assets, args.get("world", Engine.get_meta("world", "")))
	if world.is_empty():
		_give_up()
		return
	var id: String = world["id"]
	var space: String = args.get("space", world["start"]["space"])
	var layout_path := Worlds.path(assets, id, "layout", space)
	var space_path := Worlds.path(assets, id, "space", space + "-space")
	if layout_path == "" or space_path == "":
		push_error("no space \"%s\" in %s" % [space, id])
		_give_up()
		return
	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(layout_path))
	hour = float(args.get("hour", world["start"]["hour"]))
	day = float(args.get("day", world["start"]["day"]))
	var toward_sun := _toward_sun()

	var scene := Space.load_space(space_path)
	var bake: String = args.get("bake", space if FileAccess.file_exists(assets + "%s/bakes/%s.json" % [id, space]) else "")
	lit = Space.light_through_glass(scene, layout, toward_sun, assets, id, bake)
	add_child(scene)
	lamps = (load("res://lamps.gd") as GDScript).new()
	add_child(lamps)
	lamps.build(layout, scene, lit["materials"], daylight_zones(layout))
	lantern = (load("res://lantern.gd") as GDScript).new()
	add_child(lantern)
	var assets_by_id := {}
	for a in Worlds.entries(assets, id):
		assets_by_id[a["id"]] = a
	if not lantern.build(assets_by_id, assets, scene, lit["materials"]):
		lantern.queue_free()
		lantern = null
	if args.has("lamps"):  # --lamps 0.5: turned so from the start, for repeatable views (pl-co2)
		lamps.player = float(args["lamps"])
	sun = Space.add_sky(self, toward_sun, float(args.get("exposure", "0")))
	for child in get_children():
		if child is WorldEnvironment:
			env = child.environment
	# Clouds (pl-2rl.1): --clouds <cover 0..1>, the share of the sky in cloud (the manifest's
	# default, scattered fair-weather clouds; 0 for a clear sky).
	clouds = (load("res://clouds.gd") as GDScript).new()
	add_child(clouds)
	clouds.build(assets, float(args.get("clouds", "-1")))
	# The moon (pl-2rl.3): --year, or the world's.
	year = int(args.get("year", world["year"]))
	Moon.build(assets, Space.sky_material)
	moon_light = Moon.add_light(self)
	stars = Stars.new()
	stars.latitude = float(world["place"]["latitude"])
	add_child(stars)
	stars.build_over(assets, Space.sky_material)
	eyes = (load("res://eyes.gd") as GDScript).new(daylight_zones(layout), layout["walkable"])
	eyes.lamplit = lamps.rooms
	adapt = not (args.has("linear") or args.has("tour"))
	if adapt:
		var curves := {"aces": Environment.TONE_MAPPER_ACES, "agx": Environment.TONE_MAPPER_AGX, "filmic": Environment.TONE_MAPPER_FILMIC}
		env.tonemap_mode = curves[args.get("tonemap", "filmic")]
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
	walker.fov = float(args.get("fov", "60"))  # --fov: degrees, narrow for a close look at the sky
	walker.near = 0.1
	add_child(walker)
	walker.setup(layout)
	for v in layout["views"]:
		views[v["id"]] = v
	# The view to start at: asked for, or where the world starts, or (in another of its spaces)
	# the first.
	var start: String = args.get("view", world["start"]["view"] if space == world["start"]["space"] else "")
	var view: Dictionary = views.get(start, layout["views"][0])
	# Or any camera: --eye x,y,z --target x,y,z (metres), for close-up checks.
	if args.has("eye") and args.has("target"):
		view = {"eye": _xyz(args["eye"]), "target": _xyz(args["target"])}
	walker.look_from(Space._v3(view["eye"]), Space._v3(view["target"]))
	walker.current = true
	aerial = Aerial.new()
	add_child(aerial)
	aerial.setup(layout, scene)
	aerial.roof_shadows = args.has("roof_shadows")
	drafting = Drafting.new()
	add_child(drafting)
	drafting.lantern = lantern  # its glass, the last design drawn at the table (pl-0z9.10)
	if drafting.build(layout, assets, id, lit, scene, walker):
		if args.has("drafting"):  # --drafting tiling[,angle[,palette]]: open at the table
			var parts: PackedStringArray = String(args["drafting"]).split(",")
			var tiling: String = parts[0] if parts[0] != "1" else "4.8.8"
			drafting.choose(tiling, float(parts[1]) if parts.size() > 1 else drafting.design["angle"], parts[2] if parts.size() > 2 else "")
			drafting.show_panel(true)
			if args.has("drafting_t"):
				drafting.held = float(args["drafting_t"])
				drafting.watch()
			if args.has("drafting_set"):
				drafting.set_in_windows()
				drafting.show_panel(false)
		# The windows you set are kept between visits (pl-0z9.3), when you're the one walking:
		# not in a shot, a recording, a tour or a test, unless it names a record of its own.
		var driven := get_tree().get_script() != null  # a tools/ script runs the scene
		for a in ["shot", "frames_dir", "tour", "walk", "play", "glass", "drafting", "to_frame"]:
			driven = driven or args.has(a)
		if args.has("windows_record"):
			drafting.restore(String(args["windows_record"]))
		elif not driven:
			drafting.restore("user://windows/%s-%s.json" % [id, space])
		if args.has("glass"):  # --glass east-3:6.6.6:30:Kashan,east-4:4.8.8:70:Isfahan (pl-0z9.2)
			drafting.set_sentences(String(args["glass"]).split(","))
	else:
		drafting.queue_free()
		drafting = null
	_set_aloft(start == "aerial")
	if adapt:
		eye = _eye_target()
		_adapt(0.0)
	var birds := Birds.new()  # the garden's birds, along their rounds (birds.gd)
	add_child(birds)
	birds.setup(layout, scene)
	# Sound: on for play; --mute (and recordings, shots) start it off. M toggles it.
	sound = Sound.new()
	add_child(sound)
	sound.setup(layout, assets, id, args.has("mute") or args.has("shot") or args.has("frames_dir"))
	_set_up_niche(assets, id, space, layout)
	# --film_size WxH (with --frames_dir): frames drawn offscreen at that size (4K, say),
	# beyond what a window on this screen can be; the same world, its camera following the
	# shot's; supersampled as --quality high asks.
	if args.has("film_size") and args.has("frames_dir"):
		var wh: PackedStringArray = String(args["film_size"]).split("x")
		film = SubViewport.new()
		film.size = Vector2i(int(wh[0]), int(wh[1]))
		film.world_3d = get_viewport().world_3d
		film.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		film.scaling_3d_scale = get_viewport().scaling_3d_scale
		film.msaa_3d = get_viewport().msaa_3d
		film.screen_space_aa = get_viewport().screen_space_aa
		film_camera = Camera3D.new()
		film.add_child(film_camera)
		film_camera.current = true
		add_child(film)
	# The water's mirror (water.gd): --nomirror leaves the water to SSR, as before.
	if not args.has("nomirror"):
		mirror = WaterMirror.new()
		add_child(mirror)
		if mirror.setup(layout, lit, env, float(args.get("mirror_scale", "0.5"))):
			mirror.film_camera = film_camera
			mirror.on_land = sound.plop
		else:
			mirror.queue_free()
			mirror = null
	if args.has("tour"):
		tour = JSON.parse_string(FileAccess.get_file_as_string(args["tour"]))["shots"]
		# A film is the same whatever the keyboard and mouse do meanwhile (pl-iwu): no events
		# here, and no held keys (_set_aloft stops the cameras reading them).
		get_window().gui_disable_input = true
		_start_shot(0)


func _toward_sun() -> Vector3:
	return Space.sun_direction(hour, int(day), float(world["place"]["latitude"]))


# Nothing to show: quit, without running a scene that was never built.
func _give_up() -> void:
	process_mode = Node.PROCESS_MODE_DISABLED
	get_tree().quit(1)


func _throw() -> void:
	var cam := film_camera if film_camera else get_viewport().get_camera_3d()
	if mirror and cam:
		mirror.throw(cam.global_position, -cam.global_basis.z)


func _unhandled_key_input(event: InputEvent) -> void:
	if not event.pressed or event.echo:
		return
	match event.keycode:
		KEY_BRACKETLEFT: hour -= 0.25
		KEY_BRACKETRIGHT: hour += 0.25
		KEY_COMMA: day -= 7.0 if event.shift_pressed else 1.0
		KEY_PERIOD: day += 7.0 if event.shift_pressed else 1.0
		KEY_P: playing = not playing
		KEY_MINUS: lamps.turn(-1, day, hour)  # the lamps down, to out (pl-co2)
		KEY_EQUAL: lamps.turn(1, day, hour)  # and up
		KEY_T: _throw()  # a pebble into the pool, where you look (water.gd)
		KEY_V:
			_set_aloft(not aloft)


func _process(delta: float) -> void:
	frames += 1
	_update_clouds(delta)
	_niche(delta)
	if not tour.is_empty():
		_play_tour(delta)
		if args.has("frames_dir"):
			# --from_frame N: play the tour up to frame N without drawing it (to finish a
			# recording in parts, each a fresh process); --to_frame M: quit after frame M - 1.
			var first := int(args.get("from_frame", "0"))
			var warm := 4  # frames drawn (not saved) before the first, so nothing stale is kept
			if drafting:
				drafting.skipping = saved < first - warm  # keeps its time, draws nothing
			if saved < first:
				if film:
					var drawing := saved >= first - warm
					film.render_target_update_mode = SubViewport.UPDATE_ALWAYS if drawing else SubViewport.UPDATE_DISABLED
					if drawing:
						var cam: Camera3D = aerial if aloft else walker
						film_camera.global_transform = cam.global_transform
						film_camera.fov = cam.fov
						RenderingServer.force_draw(false)
				saved += 1
				return
			if film:
				film.render_target_update_mode = SubViewport.UPDATE_ALWAYS
			_save_frame()
			if args.has("to_frame") and saved >= int(args["to_frame"]):
				get_tree().quit()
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
	# Round the clock (the moon's nights, pl-2rl.3): past midnight into the next day.
	if hour >= 24.0:
		hour -= 24.0
		day += 1.0
	elif hour < 0.0:
		hour += 24.0
		day -= 1.0
	day = wrapf(day, 1.0, 366.0)
	_update_sun()
	if args.has("walk") and not aloft and frames * delta < float(args["walk"]):
		walker.walk(1.0, 0.0, delta)
		walker._place()
	sound.walk_to(walker.feet)
	if adapt:
		_adapt(delta)
	if args.has("shot") and frames == int(args.get("frames", "90")):
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(args["shot"])
		print("PL shot ", args["shot"], " at ", walker.feet, " ", label.text.get_slice("\n", 0))
		get_tree().quit()


# Give the sun, the glass and the bakes the current hour and date (only when they change).
# The clouds drift on with the sky's clock; the light shafts in the rooms dim with the sun's
# share where you stand (the shafts are Godot's fog, lit by the light itself).
func _update_clouds(delta: float) -> void:
	var cam := film_camera if film else get_viewport().get_camera_3d()
	var at := cam.global_position if cam else Vector3.ZERO
	var share: float = clouds.update(day, hour, delta, _toward_sun(), at)
	sun.light_volumetric_fog_energy = share


func _update_sun() -> void:
	var key := "%.3f %d %.3f %.3f" % [hour, int(day), lamps.player, swell_now]  # the lamps as turned, the niche's swell
	if key == shown:
		return
	shown = key
	var toward_sun := _toward_sun()
	Space.set_sun(sun, lit["materials"], lit["bakes"], toward_sun)
	sun.light_energy *= 1.0 + swell_by * swell_now
	var mo := Moon.show(moon_light, Space.sky_material, lit["materials"], lit["bakes"], year, day, hour, toward_sun, world["place"])
	moon_phase = Moon.phase_name(mo)
	night_eyes = mo["eyes"]
	var level: float = lamps.level_on(day, hour)
	if eyes:
		eyes.dark = float(mo["stars"])
		eyes.level = level
	# At the night's exposure. Brighter than the hub's, since this sky isn't black.
	lamps.show_at(float(mo["stars"]), level)
	for g in Space.glass_materials:
		g.set_shader_parameter("lamplight", LAMPLIGHT * float(mo["stars"]) * level)
	stars.show_at(day, hour, STARS * float(mo["stars"]) / (KEY * Moon.NIGHT_EYES), float(mo["faintest"]))
	if args.has("check_moon"):
		var d: Vector3 = mo["dir"]
		print("PL moon %d day %.1f hour %.2f dir %.5f %.5f %.5f lit %.4f light %.4f %s" % [year, day, hour, d.x, d.y, d.z, mo["illuminated"], mo["light"], moon_phase])
	var h := int(floor(hour))
	var m := int(round((hour - h) * 60.0)) % 60
	label.text = caption + "%d:%02d · %s %d · %s" % [h, m, _date(int(day)), year, moon_phase]
	label.visible = not args.has("bare")  # --bare: no caption at all (the film, pl-yd9)
	if not args.has("clean"):
		if aloft:
			label.text += "\n[ ] hour   , . date   P play   drag to turn   wheel/Q E zoom   WASD move   L roofs' light   V walk   M sound"
		else:
			label.text += "\n[ ] hour   , . date   P play the day   click to look, WASD to walk   V bird's-eye   M sound"


# The niche's watch and moment, if this space has the Glass Hall's niche and its table.
func _set_up_niche(assets: String, id: String, space: String, layout: Dictionary) -> void:
	if drafting == null:
		return
	var by_id := {}
	for a in Worlds.entries(assets, id):
		by_id[a["id"]] = a
	if not by_id.has("hall-window") or not by_id.has("drafting-data") or not (by_id["hall-window"]["params"] as Dictionary).has("niche"):
		return
	var window: Dictionary = by_id["hall-window"]
	var hall := Resonance.hall(
		layout,
		window["params"],
		Image.load_from_file(assets + window["mask"]),
		Image.load_from_file(assets + window["path"]),
		Image.load_from_file(assets + window.get("head", window["path"])),
		JSON.parse_string(FileAccess.get_file_as_string(assets + by_id["drafting-data"]["path"])),
		float(world["place"]["latitude"]),
	)
	# --found check: the first window set answers, whatever the light.
	var check := func(_h: Dictionary, record: Array, _d: float, _hr: float) -> String: return "" if record.is_empty() else String(record[0])
	watch = Resonance.NicheWatch.new(hall, check if args.get("found", "") == "check" else Callable())
	drafting.windows_set.connect(func() -> void: watch_due = true)
	niche_room = String(window["params"]["niche"].get("room", ""))
	# The couplet, from the Book's own text: the found ghazal's first, and Bell's first stanza.
	if by_id.has("book-divan"):
		var divan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets + by_id["book-divan"]["path"]))
		for g in divan["ghazals"]:
			if g.get("found_by", "") == "niche":
				var stanzas: Array = g.get("english", {}).get("stanzas", [[]])
				couplet = {"persian": g["couplets"][0], "english": stanzas[0]}
	if by_id.has("music-setar-shur-niche"):
		setar_path = assets + by_id["music-setar-shur-niche"]["path"]
	for s in layout.get("sounds", []):
		if s["id"] == "niche-voice":
			niche_voice = Space._v3(s["position"])
	moment = Moment.new()
	moment.setar = func() -> void:
		if setar_path != "":
			sound.once(setar_path, niche_voice)
	add_child(moment)
	# What was found is kept as the windows are: beside --windows_record's file, or in user://
	# when you're the one walking, else nowhere.
	var driven := get_tree().get_script() != null
	for a in ["shot", "frames_dir", "tour", "walk", "play", "glass", "drafting", "to_frame"]:
		driven = driven or args.has(a)
	if args.has("windows_record"):
		found_path = String(args["windows_record"]).get_basename() + ".found.json"
	elif not driven:
		found_path = "user://found/%s-%s.json" % [id, space]
	if found_path != "" and FileAccess.file_exists(found_path):
		var kept: Variant = JSON.parse_string(FileAccess.get_file_as_string(found_path))
		if kept is Array:
			found = kept


# Step the watch (every WATCH_EVERY seconds, or at once when a window was set, never while the
# moment plays or the sun is down), and play the moment.
func _niche(delta: float) -> void:
	if watch == null or not tour.is_empty():  # a tour's shots are composed: no moment in them
		return
	if moment.playing:
		moment_clock += delta
		swell_now = moment.update(moment_clock)
		return
	swell_now = 0.0
	watch_clock += delta
	if drafting.restoring or not (watch_due or watch_clock >= WATCH_EVERY):
		return
	watch_due = false
	watch_clock = 0.0
	if _toward_sun().y > 0.0 and watch.step(drafting.record, day, hour):
		_answered()


func _answered() -> void:
	# Keep the answering window even if the player later replaces it. A new
	# answer can change the shade long after the Book has gained its poem.
	if found_path != "":
		var path := "user://shade.json"
		if args.has("windows_record"):
			path = String(args["windows_record"]).get_basename() + ".shade.json"
		DirAccess.make_dir_recursive_absolute(path.get_base_dir())
		var shade := FileAccess.open(path, FileAccess.WRITE)
		if shade:
			shade.store_string(JSON.stringify({"world": world["id"], "sentence": watch.sentence}))
		else:
			push_warning("could not keep the hub shade in " + path)
	if not found.has("niche"):
		found.append("niche")
		if found_path != "":
			DirAccess.make_dir_recursive_absolute(found_path.get_base_dir())
			var f := FileAccess.open(found_path, FileAccess.WRITE)
			if f:
				f.store_string(JSON.stringify(found))
			else:
				push_warning("what was found could not be kept in " + found_path)
	moments += 1
	print("PL niche answered: found %s, moment %d" % [JSON.stringify(found), moments])
	swell_by = 0.0
	if clouds.share < 0.95:
		clouds.clear_sun(Moment.TIMING["swell"])
	else:
		swell_by = SWELL
	moment_clock = 0.0
	var there: bool = not aloft and sound.room_at(walker.feet).get("id", "") == niche_room
	if there and not couplet.is_empty():
		written += 1
		moment.begin(0.0, couplet)
	else:  # (an older build's Book has no couplet)
		moment.begin(0.0, {"persian": ["", ""], "english": []})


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
	# A named view, or the shot's own eye and target (metres).
	var view: Dictionary = {"eye": s["eye"], "target": s["target"], "name": s.get("name", "")} if s.has("eye") else views[s["view"]]
	walker.look_from(Space._v3(view["eye"]), Space._v3(view["target"]))
	walker._place()
	hour = float(s["hour"])
	day = float(s["day"])
	caption = "%s   " % s.get("name", view["name"])
	# Eyes adapting: each shot its own exposure.
	env.tonemap_exposure = pow(2.0, float(s.get("exposure", args.get("exposure", "0"))))
	# The film's shots (pl-yd9): the windows' glass, the drafting table drawing, the aerial.
	if drafting:
		drafting.quiet = true
		if s.has("glass"):
			drafting.set_window_glass(s["glass"])
		if s.has("drafting"):  # [tiling, angle, palette]: the board draws it from nothing
			var dr: Array = s["drafting"]
			drafting.choose(dr[0], float(dr[1]), dr[2])
			drafting.watch()
	var air: Dictionary = s.get("aerial", {})
	aerial.roof_shadows = bool(air.get("roof_shadows", false))  # the light as under the roofs
	_set_aloft(not air.is_empty())
	if not air.is_empty():
		aerial.yaw = deg_to_rad(float(air.get("yaw", 40.0)))
		aerial.pitch = deg_to_rad(float(air.get("pitch", 45.0)))
		aerial.distance = float(air.get("distance", aerial.span * 1.1))
		if air.has("centre"):
			aerial.center = Space._v3(air["centre"])
		aerial._place()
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
	if aloft:  # an aerial shot: turning round the centre, and coming nearer or going further
		aerial.yaw += deg_to_rad(float(s.get("pan", 0.0))) * delta
		aerial.distance *= pow(2.0, float(s.get("zoom", 0.0)) * delta)
		aerial._place()
	walker.yaw += deg_to_rad(float(s.get("pan", 0.0))) * delta
	walker.pitch += deg_to_rad(float(s.get("tilt", 0.0))) * delta
	if s.has("looks"):
		_look_along(s["looks"])
	# Rings on the water at given moments of the shot: "drops": [[x, z, seconds], ...]; and
	# pebbles thrown at the middle of the view: "throws": [seconds, ...].
	if mirror:
		for d in s.get("drops", []):
			if shot_time - delta < float(d[2]) and float(d[2]) <= shot_time:
				mirror.drop(float(d[0]), float(d[1]))
		for at in s.get("throws", []):
			if shot_time - delta < float(at) and float(at) <= shot_time:
				_throw()
	walker.walk(float(s.get("walk", 0.0)), 0.0, delta)
	walker._place()
	hour += float(s.get("hours", 0.0)) / float(s["seconds"]) * delta
	_update_sun()


# A shot that looks from one thing to another (pl-98q): "looks": [[seconds, [x, y, z]], ...], what
# it looks at when. Between two, the gaze starts and stops gently; the same twice is a hold.
func _look_along(looks: Array) -> void:
	var i := 0
	while i < looks.size() - 2 and shot_time >= float(looks[i + 1][0]):
		i += 1
	var from := _gaze(looks[i][1])
	var to := _gaze(looks[mini(i + 1, looks.size() - 1)][1])
	var start := float(looks[i][0])
	var span := float(looks[mini(i + 1, looks.size() - 1)][0]) - start
	var t := clampf((shot_time - start) / span, 0.0, 1.0) if span > 0.0 else 1.0
	var eased := t * t * t * (t * (t * 6.0 - 15.0) + 10.0)  # no jolt: its speed and pull start at 0
	walker.yaw = lerp_angle(from.x, to.x, eased)
	walker.pitch = lerpf(from.y, to.y, eased)


# The yaw and pitch from the walker's eye toward a point.
func _gaze(at: Array) -> Vector2:
	var d := Space._v3(at) - walker.global_position
	return Vector2(atan2(-d.x, -d.z), atan2(d.y, Vector2(d.x, d.z).length()))


# Draw this frame now (whether or not the window can be seen) and save it as the next PNG.
func _save_frame() -> void:
	if film:  # the film's own frame, whatever the window's size: its camera follows the shot's
		var cam: Camera3D = aerial if aloft else walker
		film_camera.global_transform = cam.global_transform
		film_camera.fov = cam.fov
		film_camera.near = cam.near
	RenderingServer.force_draw(false)
	var image := (film.get_texture() if film else get_viewport().get_texture()).get_image()
	image.save_png(args["frames_dir"].path_join("frame%06d.png" % saved))
	saved += 1


# For recordings, where a frame may take as long as it likes.
func _high_quality() -> void:
	get_viewport().scaling_3d_scale = 2.0  # supersample: 2× each way, averaged down
	RenderingServer.directional_shadow_atlas_set_size(8192, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(RenderingServer.SHADOW_QUALITY_SOFT_ULTRA)
	RenderingServer.environment_set_volumetric_fog_volume_size(192, 192)
	sun.light_angular_distance = 0.53  # the sun's disc: shadow edges soften with distance
	env.ssao_enabled = true
	env.ssao_radius = 0.8
	env.ssao_intensity = 1.4
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.05
	env.glow_hdr_threshold = 1.2


# Each room's box on the ground, its niches included, with its daylight factor (as the web's
# daylightZones): what the eyes adapt to.
static func daylight_zones(layout: Dictionary) -> Array:
	var out := []
	for r in layout["rooms"]:
		var xs := []
		var zs := []
		for p in r["floor"]:
			xs.append(float(p[0])); zs.append(float(p[1]))
		for w in r["walls"]:
			var o: Array = w["plane"]["origin"]; var u: Array = w["plane"]["u"]; var n: Array = w["plane"]["normal"]
			for op in w["openings"]:
				if op["kind"] != "niche":
					continue
				var d := float(op.get("depth", 0.0))
				for outline in op["outlines"]:
					for q in outline:
						xs.append(o[0] + q[0] * u[0] - d * n[0]); zs.append(o[2] + q[0] * u[2] - d * n[2])
		out.append([xs.min(), xs.max(), zs.min(), zs.max(), float(r["daylight"])])
	return out


# Up to the bird's-eye view, or back down to walking where you were. Aloft the roofs are cut
# away, and the sun's shadows reach the whole complex (its 80 m would end short of it seen
# from up there).
func _set_aloft(on: bool) -> void:
	aloft = on
	aerial.cutaway(on)
	aerial.current = on
	walker.current = not on
	for cam in [aerial, walker]:
		var active: bool = (cam == aerial) == on and tour.is_empty()  # a tour moves them itself
		cam.set_process(active)
		cam.set_process_unhandled_input(active)
	if on:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	sun.directional_shadow_max_distance = aerial.span * 3.5 if on else 80.0
	shown = ""  # the help line changes
	_update_sun()


# The exposure the eyes settle to, where you stand and looking where you look (eyes.gd).
# Aloft, a little less: a whole sunlit complex in view, the court's paving and the sky.
func _eye_target() -> float:
	if aloft:
		return 0.6 * night_eyes
	return night_eyes * eyes.target(Vector2(walker.feet.x, walker.feet.z), walker.yaw, walker.pitch)


# Ease the eyes toward the room's level: in 0.8 s to brighter light, 3 s to dimmer.
func _adapt(delta: float) -> void:
	var target := _eye_target()
	var tau := 0.8 if target < eye else 3.0
	eye = target + (eye - target) * exp(-delta / tau)
	env.tonemap_exposure = pow(2.0, float(args.get("exposure", "0"))) * KEY * eye


func _xyz(text: String) -> Array:
	return Array(text.split(",")).map(func(s): return float(s))
