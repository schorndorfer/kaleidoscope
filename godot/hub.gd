# The hub spike (pl-tv7.8.1, plan next action 6): a quiet room in a house at night, open to the
# sky (pl-gdo), lit by one small lamp in a pierced, glazed shade whose pattern (built by the
# core) is thrown across the walls. Grey-box: the room, a low table, the lamp.
#
#   Godot --path godot res://hub.tscn -- [--turn <degrees>] [--yaw <deg>] [--pitch <deg>]
#         [--shot <png> --frames 60] [--english] [--day <1-365> --hour <0-24>]
#         [--sky_speed <sky seconds per second>] [--check_sky] [--starlight <x>] [--exposure <stops>]
#
# Click and drag to look round; Q and E turn the shade. The far wall carries the pattern's lead
# lines as an inlay: turn the shade until its thrown lines fall on them and the mosaic
# completes; the wall opens, and the way leads into the world whose shade it is (main.tscn), where
# that world starts. --world <id> picks it; otherwise the latest resonance opens the next
# world in manifest order. --windows_record reads the same isolated save as world.gd.
# The Book holds a ghazal a world gives (pl-0z9.4) once it's found there (user://found/, as
# world.gd keeps it); --found_record <file> reads that list instead.
extends Node3D

const LAMP := Vector3(0.0, 0.95, 0.0)
const ROOM := Vector3(5.0, 3.0, 4.0)  # width, height, depth, m
const WALL_THICKNESS := 0.3  # the walls' tops show against the sky: an open room, no roof
const SHADE_RADIUS := 0.14
const SHADE_HEIGHT := 0.22
const GATE_TURN := deg_to_rad(57.0)  # where the inlay's lines and the thrown ones meet
const GATE_TOLERANCE := deg_to_rad(1.5)
const OPEN_SECONDS := 3.0

var args := {}
var materials: Array[ShaderMaterial] = []
var shade_material: ShaderMaterial
var turn := 0.0
var camera: Camera3D
var yaw := 0.0
var pitch := -0.08
var frames := 0
var gate_material: ShaderMaterial
var opening := 0.0  # seconds since the mosaic completed (0: not yet)
var hint: Label
var book: Node3D  # the Divan on its lectern (book.gd)
var english: PanelContainer  # Bell's English for the open spread, toggled with T
var english_columns: VBoxContainer
const LECTERN := Vector3(1.35, 0.0, -0.85)
const Stars := preload("res://stars.gd")
const Worlds := preload("res://worlds.gd")
# The sky's clock when the hub opens: a midsummer night, until a world can send the player back
# at its own day and hour (pl-gdo.1).
const NIGHT := {"day": 172.0, "hour": 22.0}
var beyond := {}  # the world the gate leads to, whose sky stands overhead
# The night (pl-gdo.4): the sky's radiance as it fills the open room (lamp_light.gdshaderinc's
# night_fill), cool against the lamp's warmth. --starlight scales it and the sky together.
const SKY_FILL := Color(0.08, 0.104, 0.18)
var sky: Node3D  # the night overhead (stars.gd)


func _earned_shade(assets: String) -> Image:
	var path := "user://shade.json"
	if args.has("windows_record"):
		path = String(args["windows_record"]).get_basename() + ".shade.json"
	elif args.has("shot") or args.has("found_record"):
		return null
	if not FileAccess.file_exists(path):
		return null
	var saved: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not saved is Dictionary or not saved.get("sentence") is String:
		return null
	var worlds: Array = Worlds.manifest(assets)["worlds"]
	for i in worlds.size():
		var source: String = worlds[i]["id"]
		if source != saved.get("world"):
			continue
		var data_path := Worlds.path(assets, source, "drafting", "drafting-data")
		if data_path == "":
			return null
		var table := preload("res://drafting.gd").new()
		table.data = JSON.parse_string(FileAccess.get_file_as_string(data_path))
		add_child(table)
		var image := await table.hub_shade(saved.sentence, Vector2i(1024, 256), 46.0)
		table.queue_free()
		if image != null:
			if not args.has("world"):
				beyond = worlds[(i + 1) % worlds.size()]
			print("PL shade ", saved.sentence, " -> ", beyond["id"])
		return image
	return null


func _ready() -> void:
	var argv := OS.get_cmdline_user_args()
	for i in range(argv.size()):
		if argv[i].begins_with("--"):
			var has_value := i + 1 < argv.size() and not argv[i + 1].begins_with("--")
			args[argv[i].substr(2)] = argv[i + 1] if has_value else "1"
	turn = deg_to_rad(float(args.get("turn", "0")))
	var assets := Worlds.assets_dir()
	beyond = Worlds.find(assets, args.get("world", ""))
	if beyond.is_empty():
		process_mode = Node.PROCESS_MODE_DISABLED
		get_tree().quit(1)
		return
	set_process(false)
	var image := await _earned_shade(assets)
	set_process(true)
	if image == null:
		image = Image.load_from_file(Worlds.path(assets, beyond["id"], "shade", beyond["shade"]))
	image.generate_mipmaps()
	var glass := ImageTexture.create_from_image(image)

	var lit := load("res://lamp_light.gdshader") as Shader
	var surface := func(color: Color) -> ShaderMaterial:
		var m := ShaderMaterial.new()
		m.shader = lit
		m.set_shader_parameter("albedo_color", color)
		m.set_shader_parameter("lamp_position", LAMP)
		m.set_shader_parameter("shade_radius", SHADE_RADIUS)
		m.set_shader_parameter("shade_height", SHADE_HEIGHT)
		m.set_shader_parameter("shade_glass", glass)
		materials.append(m)
		return m

	# The room: plaster walls open to the sky, a wooden floor, seen from inside.
	# The gate: the back wall (z = -ROOM.z / 2, facing the room), inlaid with the pattern.
	var gate := CSGBox3D.new()
	gate.size = Vector3(ROOM.x - 0.02, ROOM.y - 0.02, 0.01)
	gate.position = Vector3(0, ROOM.y / 2, -ROOM.z / 2 + 0.006)
	gate_material = surface.call(Color(0.78, 0.74, 0.68))
	gate_material.set_shader_parameter("is_gate", true)
	gate_material.set_shader_parameter("gate_turn", GATE_TURN)
	gate.material = gate_material
	add_child(gate)
	# Four walls and no roof (pl-gdo.2): the room stands open to the night sky. Each wall a slab
	# outside the room's box, so its inner face is where the old one was and its top, a
	# coping, shows against the sky.
	var plaster: ShaderMaterial = surface.call(Color(0.78, 0.74, 0.68))
	var t := WALL_THICKNESS
	for w in [
		[Vector3(ROOM.x + 2 * t, ROOM.y, t), Vector3(0, ROOM.y / 2, -ROOM.z / 2 - t / 2)],
		[Vector3(ROOM.x + 2 * t, ROOM.y, t), Vector3(0, ROOM.y / 2, ROOM.z / 2 + t / 2)],
		[Vector3(t, ROOM.y, ROOM.z), Vector3(-ROOM.x / 2 - t / 2, ROOM.y / 2, 0)],
		[Vector3(t, ROOM.y, ROOM.z), Vector3(ROOM.x / 2 + t / 2, ROOM.y / 2, 0)],
	]:
		var wall := CSGBox3D.new()
		wall.size = w[0]
		wall.position = w[1]
		wall.material = plaster
		add_child(wall)
	var floor_box := CSGBox3D.new()
	floor_box.size = Vector3(ROOM.x, 0.02, ROOM.z)
	floor_box.position = Vector3(0, 0.01, 0)
	floor_box.material = surface.call(Color(0.32, 0.22, 0.14))
	add_child(floor_box)
	# A low table, and the lamp's foot on it.
	var table := CSGBox3D.new()
	table.size = Vector3(0.9, 0.06, 0.6)
	table.position = Vector3(0, 0.62, 0)
	table.material = surface.call(Color(0.28, 0.18, 0.1))
	add_child(table)
	for leg in [Vector2(-0.4, -0.26), Vector2(0.4, -0.26), Vector2(-0.4, 0.26), Vector2(0.4, 0.26)]:
		var l := CSGBox3D.new()
		l.size = Vector3(0.05, 0.6, 0.05)
		l.position = Vector3(leg.x, 0.3, leg.y)
		l.material = table.material
		add_child(l)
	var foot := CSGCylinder3D.new()
	foot.radius = 0.05
	foot.height = 0.25
	foot.position = Vector3(0, 0.77, 0)
	foot.material = surface.call(Color(0.5, 0.38, 0.2))
	add_child(foot)

	# The lamp: a warm point light, and the shade glowing round it.
	var lamp := OmniLight3D.new()
	lamp.position = LAMP
	lamp.light_color = Color(1.0, 0.78, 0.5)
	lamp.light_energy = 4.0
	lamp.omni_range = 9.0
	lamp.omni_attenuation = 1.6
	lamp.shadow_enabled = true
	add_child(lamp)
	var shade := MeshInstance3D.new()
	var cylinder := CylinderMesh.new()
	cylinder.top_radius = SHADE_RADIUS
	cylinder.bottom_radius = SHADE_RADIUS
	cylinder.height = SHADE_HEIGHT
	cylinder.cap_top = false
	cylinder.cap_bottom = false
	shade.mesh = cylinder
	shade.position = LAMP
	shade.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF  # the shader throws its pattern
	shade_material = ShaderMaterial.new()
	shade_material.shader = load("res://lamp_shade.gdshader")
	shade_material.set_shader_parameter("shade_glass", glass)
	shade.material_override = shade_material
	add_child(shade)

	# The Book: a Divan of Hafez on a lectern beside the lamp, turned toward the room.
	book = (load("res://book.gd") as GDScript).new()
	book.position = LECTERN
	book.rotation.y = atan2(-LECTERN.x, 0.8 - LECTERN.z)
	add_child(book)
	# Ghazals found in the worlds join the Book (pl-0z9.4); --found_record <file> reads that
	# instead of what's kept.
	if args.has("found_record"):
		var kept: Variant = JSON.parse_string(FileAccess.get_file_as_string(String(args["found_record"])))
		book.found = kept if kept is Array else []
	else:
		book.found = book.found_kept()
	var lamp_params := {
		"lamp_position": LAMP, "shade_radius": SHADE_RADIUS, "shade_height": SHADE_HEIGHT,
		"shade_glass": glass, "shade_turn": turn,
	}
	# The Book is the hub's own, whichever world its pages were built with.
	for a in Worlds.manifest(assets)["assets"]:
		if a["kind"] == "book-layout":
			await book.build(assets + String(a["path"]).get_base_dir() + "/", lamp_params)
	materials.append_array(book.materials)
	if args.has("book_spread"):
		book.spread = int(args["book_spread"])
		book._show()
	if args.has("book_hold"):
		book.hold(float(args["book_hold"]))
	if args.has("book_pages"):  # save the drawn pages, to check the calligraphy's layout
		for i in range(book.pages.size()):
			book.pages[i].get_image().save_png(String(args["book_pages"]).path_join("page%d.png" % i))

	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.0, 0.0, 0.0)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_energy = 0.0
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = pow(2.0, float(args.get("exposure", "0")))
	env.glow_enabled = true
	# Overhead, the real sky over the world beyond the gate (pl-gdo): the hub
	# is always night, so its stars are the ones above that world now, sun or no sun.
	sky = Stars.new()
	sky.latitude = float(beyond["place"]["latitude"])
	sky.day = float(args.get("day", NIGHT["day"]))
	sky.hour = float(args.get("hour", NIGHT["hour"]))
	sky.speed = float(args.get("sky_speed", "1"))
	add_child(sky)
	env.background_mode = Environment.BG_SKY
	env.sky = sky.build(assets)
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	var starlight := float(args.get("starlight", "1"))
	for m in materials:
		m.set_shader_parameter("sky_fill", SKY_FILL * starlight)
		m.set_shader_parameter("room_height", ROOM.y)
	if args.has("check_sky"):  # where Polaris, Vega, Betelgeuse and Sirius stand, then quit
		for s in [["Polaris", 37.9529, 89.2642], ["Vega", 279.2346, 38.7836],
				["Betelgeuse", 88.7929, 7.4069], ["Sirius", 101.2871, -16.7161]]:
			var aa := Stars.altitude_azimuth(s[1], s[2], sky.day, sky.hour, sky.latitude)
			print("PL sky %s alt %.1f az %.1f (day %.3f hour %.4f)" % [s[0], aa.x, aa.y, sky.day, sky.hour])
		get_tree().quit()
		return
	var world := WorldEnvironment.new()
	world.environment = env
	add_child(world)

	var layer := CanvasLayer.new()
	hint = Label.new()
	hint.text = "Q and E turn the lamp's shade"
	if not book.pages.is_empty():
		hint.text += " · ← → turn the Book's pages · T Bell's English"
	hint.position = Vector2(14, 10)
	hint.add_theme_color_override("font_color", Color(0.96, 0.9, 0.78, 0.8))
	layer.add_child(hint)
	# Bell's English (1897), never on the Book's pages: T lays it over the scene to read, one
	# column per ghazal on the open spread, following the pages as they turn; T again returns
	# to the Book (pl-eg7.6). (The window is portrait and the open book fills its width, so a
	# panel beside it would cover it anyway.)
	english = PanelContainer.new()
	var panel := StyleBoxFlat.new()
	panel.bg_color = Color(0.07, 0.05, 0.04, 0.9)
	panel.set_content_margin_all(18)
	panel.set_corner_radius_all(4)
	english.add_theme_stylebox_override("panel", panel)
	english.set_anchors_preset(Control.PRESET_FULL_RECT)
	english.offset_left = 14; english.offset_right = -14
	english.offset_top = 40; english.offset_bottom = -14
	english_columns = VBoxContainer.new()
	english.add_child(english_columns)
	english.visible = args.has("english")
	layer.add_child(english)
	book.spread_shown.connect(func(_g: Array) -> void: _show_english())
	_show_english()
	add_child(layer)

	camera = Camera3D.new()
	camera.fov = 70.0
	camera.position = Vector3(-1.6, 1.45, 1.5)
	yaw = deg_to_rad(float(args.get("yaw", "-35")))
	pitch = deg_to_rad(float(args.get("pitch", str(rad_to_deg(pitch)))))
	add_child(camera)
	if args.get("view", "") == "book":  # stand at the lectern, looking down at the open book
		var facing := Basis(Vector3.UP, book.rotation.y)
		camera.position = LECTERN + facing * Vector3(0, 1.36, 0.42)
		camera.look_at(LECTERN + Vector3(0, 1.0, 0) + facing * Vector3(0, 0, 0.02))
		yaw = camera.rotation.y
		pitch = camera.rotation.x
	_place()
	_set_turn()


func _unhandled_input(event: InputEvent) -> void:
	# A Persian book: the next spread comes from the left page turning over to the right.
	if event is InputEventKey and event.pressed and not event.echo and book and not book.pages.is_empty():
		if event.keycode == KEY_RIGHT:
			book.turn(1)
		elif event.keycode == KEY_LEFT:
			book.turn(-1)
		elif event.keycode == KEY_T:
			english.visible = not english.visible
	if event is InputEventMouseMotion and (event.button_mask & MOUSE_BUTTON_MASK_LEFT):
		yaw -= event.relative.x * 0.004
		pitch = clampf(pitch - event.relative.y * 0.004, -1.3, 1.3)
		_place()


func _process(delta: float) -> void:
	frames += 1
	var t := float(Input.is_key_pressed(KEY_E)) - float(Input.is_key_pressed(KEY_Q))
	if args.has("spin"):
		t += float(args["spin"])
	if t != 0.0 and opening == 0.0:
		turn += t * 0.4 * delta
		_set_turn()
	# The mosaic completes when the thrown lines fall on the inlaid ones; then the wall opens.
	if opening == 0.0 and absf(angle_difference(turn, GATE_TURN)) < GATE_TOLERANCE:
		turn = GATE_TURN
		_set_turn()
		opening = 0.001
		if hint:  # still null while the Book is drawn (--turn can start at the gate)
			hint.text = ""
		print("PL the mosaic completes")
	if opening > 0.0:
		opening += delta
		gate_material.set_shader_parameter("gate_open", clampf(opening / OPEN_SECONDS, 0.0, 1.0))
		# (--shot stays to photograph the hub, unless --through asks to follow.)
		if opening > OPEN_SECONDS + 0.5 and (not args.has("shot") or args.has("through")):
			Engine.set_meta("world", beyond["id"])
			get_tree().change_scene_to_file("res://main.tscn")
	if args.has("shot") and not args.has("through") and frames == int(args.get("frames", "60")):
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(args["shot"])
		print("PL shot ", args["shot"])
		get_tree().quit()


func _show_english() -> void:
	for c in english_columns.get_children():
		c.queue_free()
	var poems: Array = book.english_open()
	var row := HBoxContainer.new()
	row.size_flags_vertical = Control.SIZE_EXPAND_FILL
	row.add_theme_constant_override("separation", 24)
	english_columns.add_child(row)
	# 12 px: Bell's longest poem (32 lines in five stanzas) fits the portrait window's height,
	# and most of her lines its half-width, without wrapping.
	for p in poems:
		row.add_child(_english_label(p["title"] + "\n\n" + p["text"], 12))
	if poems.is_empty():
		row.add_child(_english_label("No ghazal on these pages.", 12))
	else:
		english_columns.add_child(_english_label("— " + book.english_credit(), 11))


func _english_label(text: String, size: int) -> Label:
	var label := Label.new()
	label.text = text
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	label.size_flags_vertical = Control.SIZE_SHRINK_BEGIN  # columns start level, at the top
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", Color(0.96, 0.9, 0.78))
	return label


func _set_turn() -> void:
	for m in materials:
		m.set_shader_parameter("shade_turn", turn)
	shade_material.set_shader_parameter("shade_turn", turn)


func _place() -> void:
	camera.rotation = Vector3(pitch, yaw, 0)
