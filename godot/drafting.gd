# The drafting table in Godot (pl-s35.11), as the web viewer's (web/src/drafting.ts, pl-aul.1-3,
# pl-rgs): a table in the Glass Hall where you draw star patterns as the glass's were drawn.
# Walk up to it and press E: choose the tiling (six Archimedean ones, Penrose rhombs, girih),
# turn the contact angle, pick a palette, watch the pattern drawn from nothing, and set it in
# the hall's east windows, whose light follows. The drawing lies on the table too, lit through
# the glass like every surface.
#
# From the core (build-assets' "drafting-data", persia/drafting.py): the tilings, palettes,
# usual angles, girih's patch, and reference stars and Penrose pieces this port checks itself
# against at load ("PL drafting port", printed). Hankin's star (regular polygons), the
# irregular tiles' pairing (Penrose rhombs), Penrose's deflation and the cutting of a tile
# into the pieces its straps enclose are ported from the core, as the web's are.
#
# For checks: --drafting <tiling>[,<angle>[,<palette>]] opens the table at the start, with
# --drafting_t <0-1> held at that moment of the drawing, and --drafting_set setting it in
# the windows.
extends Node3D

const Worlds := preload("res://worlds.gd")
const REACH := 1.7  # metres: near enough to the table to draw at it
const DRAW_SECONDS := 9.0
const PENCIL := Color("#f6edd5")
const RAY := Color("#f2c46b")
const GIRIH := "girih"
const PENROSE := "penrose"
const PENROSE_RADIUS := 1.8  # edges: Penrose drawn at a given radius matches the others' stars
const DARB := "darb-i-imam"  # girih within girih (pl-1gd, pl-s35.12)
const DARB_RADIUS := 5.0  # small edges: drawn at a given radius, a large decagon nearly fills the view
const PHI := 1.6180339887498949
# Godot's vectors are single precision (about 1e-7 of their size): tolerances to match, where
# the core's and the web's are 1e-7 to 1e-9.
const EPS := 1e-5
const NAMES := {
	"4.4.4.4": "squares (4.4.4.4)", "6.6.6": "hexagons (6.6.6)",
	"4.8.8": "octagons and squares (4.8.8)", "3.12.12": "dodecagons and triangles (3.12.12)",
	"4.6.12": "dodecagons, hexagons, squares (4.6.12)", "3.4.6.4": "hexagons, squares, triangles (3.4.6.4)",
	"penrose": "Penrose rhombs (never repeating)", "girih": "Girih",
	"darb-i-imam": "Darb-i Imam",
}
const CAPTIONS := {
	"hankin": "From the middle of every edge two lines leave at the contact angle θ, and where neighbouring edges' lines meet they make a star's points (Hankin's method). A small angle opens the stars wide; near 90° they grow sharp and thin.",
	"penrose": "Penrose rhombs: a thick one (72° and 108°) and a thin one (36° and 144°) tile the plane without ever repeating, made by cutting triangles by the golden ratio again and again. Hankin's rays make tenfold stars and rosettes that never fall into a repeat.",
	"darb": "Girih within girih, as at the Darb-i Imam shrine in Isfahan (1453): large decagons and bowties, each filled with small girih tiles 2φ³ times smaller, their straps running on unbroken from one large tile to the next; the large tiles' own straps lie over them as wide bands. The rules are read from Lu & Steinhardt (2007).",
	"girih": "Girih: five tiles, every angle a multiple of 36°, laid edge to edge. From the middle of every edge a strap leaves at 54°; where tiles meet, their straps run straight on across the edge, so the tiles vanish and only the strapwork is left.",
}

var data := {}
var design := {"tiling": "4.8.8", "angle": 62.0, "palette": "Shiraz", "construction": true, "scale": 1.0}
var at := Vector3.ZERO  # the table, on the floor under the board's centre
var near := false
var open := false
var t := 1.0  # the drawing being made, 0 to 1
var drawing_since := -1.0  # seconds; -1 when not playing
var watched := false
var walker: Node
var held := -1.0  # --drafting_t: the drawing held at this moment

var _board_vp: SubViewport
var _board: Node2D
var _view_vp: SubViewport
var _view: Node2D
var _panel: Control
var _prompt: Label
const DRAW_HINT := "Press E to draw"
var _confirmation_left := 0.0
var _applying := false
var _caption: Label
var _angle: HSlider
var _tiling: OptionButton
var _palette: OptionButton
var _angle_out: Label
var _scale: HSlider
var _scale_out: Label
var _set_in: Button
var _window_choice: OptionButton  # all the east windows (0), or one: 1 the northernmost, ...
const WINDOW_NAMES := [
	"the northernmost window", "the 2nd window from the north", "the 3rd window from the north",
	"the 3rd window from the south", "the 2nd window from the south", "the southernmost window",
]
var _windows := {}  # the hall's east windows: frame, mask, origin, scale, pane index, glass material
var _materials: Array = []  # every surface's material, for the windows' new glass
var _glass_vp: SubViewport
var _assets_by_id := {}
var _assets_dir := ""
var quiet := false  # in a tour: no prompt on screen
## A window was set (at the table, or again from the record): the niche's watch looks at once.
signal windows_set

# The windows set this visit, as sentences, oldest first; kept between visits in record_path
# (pl-0z9.3), "" for a run that keeps nothing (tests, tours). restoring: still setting them
# again at the start.
var record: Array = []
var record_path := ""
# The drafting table's lamp (lantern.gd, pl-0z9.10; world.gd hands it over): its glass is the last
# design drawn here (girih and the Darb-i Imam aside: they can't be set in the windows either),
# kept beside the record (windows-drawn.json by windows.json) when the record is.
var lantern: Node3D = null
var lantern_design := {}
var drawn_path := ""
var opening := {}  # the design the table opens on before anything is drawn
var _lantern_vp: SubViewport
var _lantern_drawer: Node2D
var _lantern_n := 0
var restoring := false
var skipping := false  # a tour fast-forwarding to its first frame: keep time, don't draw


## Set up from the layout and the assets; `lit` is space.gd's light_through_glass result.
func build(layout: Dictionary, assets: String, world_id: String, lit: Dictionary, scene: Node3D, walker_node: Node) -> bool:
	walker = walker_node
	_materials = lit["materials"]
	var by_id := {}
	for a in Worlds.entries(assets, world_id):
		by_id[a["id"]] = a
	_assets_by_id = by_id
	_assets_dir = assets
	var table: Dictionary = {}
	for o in layout["objects"]:
		if o["asset"] == "drafting-table":
			table = o
	if table.is_empty() or not by_id.has("drafting-data"):
		return false
	data = JSON.parse_string(FileAccess.get_file_as_string(assets + by_id["drafting-data"]["path"]))
	at = Vector3(table["position"][0], table["position"][1], table["position"][2])
	design["angle"] = float(data["tilings"]["4.8.8"]["default_angle"])
	design["palette"] = data["palettes"].keys()[0]
	opening = design.duplicate()
	print("PL drafting port: stars ", port_error(), ", penrose ", penrose_error())

	# The sheet on the board, a millimetre a pixel, lit like every surface.
	var w := float(data["table"]["width"]) - 0.08
	var d := float(data["table"]["depth"]) - 0.08
	_board_vp = _viewport(Vector2i(roundi(w * 1000), roundi(d * 1000)))
	_board = _drawer(_board_vp, 70.0)
	var sheet := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(w, d)
	sheet.mesh = plane
	sheet.position = at + Vector3(0, float(data["table"]["height"]) + 0.002, 0)
	sheet.rotation.y = deg_to_rad(float(table.get("rotation_y", 0.0)))
	sheet.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var base: ShaderMaterial = null
	for m in _materials:
		if (m as ShaderMaterial).shader.resource_path.ends_with("space.gdshader"):
			base = m
			break
	var mat := base.duplicate() as ShaderMaterial
	mat.set_shader_parameter("albedo_color", Color.WHITE)
	mat.set_shader_parameter("use_texture", true)
	mat.set_shader_parameter("use_vertex_color", false)
	mat.set_shader_parameter("alpha_cut", false)
	mat.set_shader_parameter("albedo_texture", _board_vp.get_texture())
	sheet.material_override = mat
	_materials.append(mat)  # set_sun turns its sun with the rest
	scene.add_child(sheet)

	_windows_from(layout, assets, by_id, scene)
	_build_panel()
	redraw()
	return true


func _viewport(size: Vector2i) -> SubViewport:
	var vp := SubViewport.new()
	vp.size = size
	vp.transparent_bg = false
	vp.msaa_2d = Viewport.MSAA_4X  # smooths the batched strokes (Fills), drawn without feathering
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	add_child(vp)
	return vp


func _drawer(vp: SubViewport, radius: float) -> Node2D:
	var node := Drawing.new()
	node.table = self
	node.radius = radius
	vp.add_child(node)
	return node


## Draws the pattern into its viewport (the table's `draw_pattern`).
class Drawing extends Node2D:
	var table: Node
	var radius := 70.0
	var origin := Vector2(-1, -1)  # where the pattern is centred; the viewport's middle if unset
	var design_override := {}

	func _draw() -> void:
		var size := Vector2(get_viewport().size)
		var o := origin if origin.x >= 0 else size / 2.0
		var d: Dictionary = design_override if not design_override.is_empty() else table.design
		table.draw_pattern(self, size, d, radius, 1.0 if not design_override.is_empty() else table.t, o)


func redraw() -> void:
	for pair in [[_board_vp, _board], [_view_vp, _view]]:
		if pair[0] == null or (pair[0] == _view_vp and not open):
			continue  # the panel's copy only while the panel is open (show_panel redraws it)
		pair[1].queue_redraw()
		pair[0].render_target_update_mode = SubViewport.UPDATE_ONCE


func _process(delta: float) -> void:
	if walker and data:
		var feet: Vector3 = walker.feet
		near = Vector2(feet.x - at.x, feet.z - at.z).length() < REACH and absf(feet.y - at.y) < 2.5
		if _confirmation_left > 0:
			_confirmation_left = maxf(0, _confirmation_left - delta)
			if _confirmation_left == 0:
				_prompt.text = DRAW_HINT
		_prompt.visible = (near or _confirmation_left > 0) and not open and not quiet
	if drawing_since >= 0.0:
		drawing_since += delta
		t = minf(1.0, drawing_since / DRAW_SECONDS)
		if held >= 0.0:
			t = held
		if not skipping:
			redraw()
		if t >= 1.0 or held >= 0.0:
			drawing_since = -1.0 if held < 0.0 else drawing_since


func _unhandled_key_input(event: InputEvent) -> void:
	if not event.pressed or event.echo:
		return
	if event.keycode == KEY_E and (near or open):
		show_panel(not open)
		get_viewport().set_input_as_handled()
	elif event.keycode == KEY_ESCAPE and open:
		show_panel(false)
		get_viewport().set_input_as_handled()


func show_panel(on: bool) -> void:
	if _applying:
		return
	open = on
	_panel.visible = on
	if walker:
		walker.set_process(not on)
		walker.set_process_unhandled_input(not on)
	if on:
		_confirmation_left = 0
		_prompt.text = DRAW_HINT
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		if not watched:
			watch()
	redraw()


## Draw the pattern from nothing, on the panel and the sheet.
func watch() -> void:
	watched = true
	drawing_since = 0.0
	t = 0.0


# --------------------------------------------------------------------------- the panel


func _size_prompt() -> void:
	var height := get_viewport().get_visible_rect().size.y
	_prompt.add_theme_font_size_override("font_size", clampi(roundi(height / 30.0), 30, 56))


func _size_controls() -> void:
	var size := get_viewport().get_visible_rect().size
	var px := clampi(roundi(minf(size.y / 36.0, size.x / 46.0)), 20, 36)
	_panel.theme.default_font_size = px
	_tiling.custom_minimum_size.x = px * 11
	_panel.theme.set_constant("separation", "VBoxContainer", clampi(roundi(size.y / 52), 8, 36))
	_panel.theme.set_constant("h_separation", "HFlowContainer", px + 8)
	_panel.theme.set_constant("v_separation", "HFlowContainer", roundi(px * 0.5))
	_panel.theme.set_constant("separation", "HBoxContainer", roundi(px * 0.45))
	_caption.add_theme_font_size_override("font_size", maxi(18, px - 2))
	_caption.custom_minimum_size.x = minf(size.x - 64, px * 44)
	for menu in [_tiling, _palette, _window_choice]:
		menu.get_popup().add_theme_font_size_override("font_size", px)


func _controls_row(col: VBoxContainer) -> HFlowContainer:
	var row := HFlowContainer.new()
	row.alignment = FlowContainer.ALIGNMENT_CENTER
	col.add_child(row)
	return row


func _build_panel() -> void:
	var layer := CanvasLayer.new()
	layer.layer = 5
	add_child(layer)
	_prompt = Label.new()
	_prompt.text = DRAW_HINT
	_prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_prompt.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_prompt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_prompt.add_theme_color_override("font_color", Color(0.95, 0.89, 0.72))
	_prompt.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
	_prompt.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	_prompt.add_theme_constant_override("outline_size", 4)
	_prompt.visible = false
	layer.add_child(_prompt)
	# Leave the drawing visible above the prompt, with room for wrapping in portrait.
	_prompt.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_prompt.set_anchor(SIDE_TOP, 0.60, true)
	_prompt.set_anchor(SIDE_BOTTOM, 0.90, true)
	_prompt.offset_left = 16
	_prompt.offset_right = -16
	get_viewport().size_changed.connect(_size_prompt)
	_size_prompt()

	_panel = PanelContainer.new()
	_panel.theme = Theme.new()
	_panel.set_anchors_preset(Control.PRESET_FULL_RECT)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.012, 0.008, 0.004, 0.88)
	bg.set_content_margin_all(12)
	_panel.add_theme_stylebox_override("panel", bg)
	_panel.visible = false
	layer.add_child(_panel)
	var scroll := ScrollContainer.new()
	_panel.add_child(scroll)
	var col := VBoxContainer.new()
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	scroll.add_child(col)
	var side := 620
	_view_vp = _viewport(Vector2i(side, side))
	_view = _drawer(_view_vp, side / 5.0)
	var view := TextureRect.new()
	view.texture = _view_vp.get_texture()
	# Keep the pattern's drawing resolution independent of the space left by wrapped controls.
	view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	view.custom_minimum_size.y = 132
	view.size_flags_vertical = Control.SIZE_EXPAND_FILL
	view.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	col.add_child(view)

	var row := _controls_row(col)
	var tiling := OptionButton.new()
	tiling.fit_to_longest_item = false
	tiling.clip_text = true
	_tiling = tiling
	var names: Array = data["tilings"].keys() + [PENROSE, GIRIH] + ([DARB] if data.has("darb") else [])
	for n in names:
		tiling.add_item(NAMES.get(n, n))
		tiling.set_item_metadata(tiling.item_count - 1, n)
	tiling.select(names.find(design["tiling"]))
	row.add_child(_labelled("Tiling", tiling))
	_angle = HSlider.new()
	_angle.min_value = 1
	_angle.max_value = 89
	_angle.step = 0.5
	_angle.value = design["angle"]
	_angle.custom_minimum_size = Vector2(180, 0)
	_angle_out = Label.new()
	row.add_child(_labelled("Contact angle", _angle, _angle_out))
	_scale = HSlider.new()  # the stars' size relative to the glass's own (pl-0z9.4)
	_scale.min_value = 0.3
	_scale.max_value = 1.0
	_scale.step = 0.05
	_scale.value = design["scale"]
	_scale.custom_minimum_size = Vector2(120, 0)
	_scale_out = Label.new()
	row.add_child(_labelled("Scale", _scale, _scale_out))
	var palette := OptionButton.new()
	_palette = palette
	for p in data["palettes"].keys():
		palette.add_item(p)
	row.add_child(_labelled("Palette", palette))
	row = _controls_row(col)
	var constr := CheckBox.new()
	constr.button_pressed = true
	row.add_child(_labelled("Construction", constr))
	var watch_b := Button.new()
	watch_b.text = "Watch it drawn"
	row.add_child(watch_b)
	_window_choice = OptionButton.new()
	_window_choice.add_item("all the east windows")
	var strips: Array = _windows.get("strips", [])
	for k in range(strips.size()):
		_window_choice.add_item(WINDOW_NAMES[k].replace(" window", "") if k < WINDOW_NAMES.size() else "window %d" % (k + 1))
	_window_choice.select(int(_windows.get("nearest", -1)) + 1)
	var window_row := _labelled("Window", _window_choice)
	window_row.visible = not _windows.is_empty() and not strips.is_empty()
	row.add_child(window_row)
	_set_in = Button.new()
	_set_in.visible = not _windows.is_empty()
	var set_label := func() -> void:
		_set_in.text = "Set it in the windows" if _window_choice.selected == 0 else "Set it in the window"
	set_label.call()
	_window_choice.item_selected.connect(func(_i: int) -> void: set_label.call())
	row.add_child(_set_in)
	var close := Button.new()
	close.text = "Close (E)"
	row.add_child(close)
	_caption = Label.new()
	_caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_caption.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	_caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(_caption)
	get_viewport().size_changed.connect(_size_controls)
	_size_controls()

	var update := func() -> void:
		design["tiling"] = tiling.get_item_metadata(tiling.selected)
		design["angle"] = _angle.value
		design["palette"] = palette.get_item_text(palette.selected)
		design["construction"] = constr.button_pressed
		design["scale"] = _scale.value
		_scale_out.text = "%d%%" % roundi(_scale.value * 100)
		var g: bool = design["tiling"] in [GIRIH, DARB]  # straps at girih's own 54°
		_angle.visible = not g
		_angle_out.text = ("%d°" % int(data["girih"]["strap_angle"])) if g else ("%.1f°" % design["angle"])
		_caption.text = _caption_for(design["tiling"])
		if g:
			design["angle"] = float(data["girih"]["strap_angle"])
		drawing_since = -1.0
		t = 1.0
		redraw()
		_draw_lantern()
	tiling.item_selected.connect(func(_i: int) -> void:
		var n: String = tiling.get_item_metadata(tiling.selected)
		if n == PENROSE:
			_angle.set_value_no_signal(float(data["penrose"]["default_angle"]))
		elif n != GIRIH and n != DARB:
			_angle.set_value_no_signal(float(data["tilings"][n]["default_angle"]))
		update.call())
	_angle.value_changed.connect(func(_v: float) -> void: update.call())
	_scale.value_changed.connect(func(_v: float) -> void: update.call())
	palette.item_selected.connect(func(_i: int) -> void: update.call())
	constr.toggled.connect(func(_b: bool) -> void: update.call())
	watch_b.pressed.connect(watch)
	_set_in.pressed.connect(_apply_from_table)
	close.pressed.connect(func() -> void: show_panel(false))
	update.call()


func _apply_from_table() -> void:
	if _applying or restoring or _set_in.disabled:
		return
	var choice := _window_choice.selected
	var target: String = WINDOW_NAMES[choice - 1] if choice > 0 and choice <= WINDOW_NAMES.size() else _window_choice.get_item_text(choice)
	# Keep the controls still while the GPU composes the glass over two frames.
	_applying = true
	_panel.visible = false
	await set_in_windows(choice - 1)
	_applying = false
	show_panel(false)
	_prompt.text = "%s glass set in %s" % [design["palette"], target]
	_confirmation_left = 4.0


func _labelled(text: String, a: Control, b: Control = null) -> HBoxContainer:
	var box := HBoxContainer.new()
	a.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var l := Label.new()
	l.text = text
	box.add_child(l)
	box.add_child(a)
	if b:
		box.add_child(b)
	return box


## Choose a design from outside (--drafting): tiling, angle, palette.
func choose(tiling: String, angle: float, palette: String, scale: float = 1.0) -> void:
	if tiling in [GIRIH, DARB]:
		angle = float(data["girih"]["strap_angle"])
	design["tiling"] = tiling
	design["angle"] = angle
	design["scale"] = scale
	_scale.set_value_no_signal(scale)
	_scale_out.text = "%d%%" % roundi(scale * 100)
	if palette != "":
		design["palette"] = palette
	watched = true  # don't play over what was asked for
	for i in _tiling.item_count:
		if _tiling.get_item_metadata(i) == tiling:
			_tiling.select(i)
	for i in _palette.item_count:
		if _palette.get_item_text(i) == design["palette"]:
			_palette.select(i)
	_angle.set_value_no_signal(angle)
	_angle_out.text = "%.1f°" % angle
	_caption.text = _caption_for(tiling)
	_angle.visible = not (tiling in [GIRIH, DARB])
	redraw()
	_draw_lantern()


# --------------------------------------------------------------------------- the windows


func _windows_from(layout: Dictionary, assets: String, by_id: Dictionary, scene: Node3D) -> void:
	if not by_id.has("hall-window"):
		return
	var pane := -1
	var i := 0
	var plane := {}
	var panel := {}
	for room in layout["rooms"]:  # in space.gd's order: windows room by room, then skylights
		for wall in room["walls"]:
			for o in wall["openings"]:
				if o["kind"] == "window" and o.has("glass") and o.has("panel"):
					if o["id"] == "hall-east-glass":
						pane = i
						plane = wall["plane"]
						panel = o["panel"]
					i += 1
		if room.has("skylight"):
			i += 1
	if pane < 0 or pane >= 4:
		return
	var glass_mat: ShaderMaterial = null
	for m in scene.find_children("hall-east-glass*", "MeshInstance3D", true, false):
		var mm := m as MeshInstance3D
		for s in range(mm.mesh.get_surface_count()):
			var sm := mm.get_surface_override_material(s) as ShaderMaterial
			if sm and sm.shader.resource_path.ends_with("glass.gdshader"):
				glass_mat = sm
	var a: Dictionary = by_id["hall-window"]
	# Each window's strip of the picture, north to south (persia/drafting.py window_strips), and
	# the one nearest the table, which the panel offers first (pl-0z9.2).
	var strips: Array = a["params"].get("windows", [])
	var nearest := 0
	var best := INF
	for k in range(strips.size()):
		var x := float(panel["x0"]) + (float(strips[k]["u0"]) + float(strips[k]["u1"])) / 2.0 * (float(panel["x1"]) - float(panel["x0"]))
		var o3 := Vector3(plane["origin"][0], plane["origin"][1], plane["origin"][2])
		var u3 := Vector3(plane["u"][0], plane["u"][1], plane["u"][2])
		var dist := (o3 + u3 * x).distance_to(at)
		if dist < best:
			best = dist
			nearest = k
	_windows = {
		"strips": strips,
		"nearest": nearest,
		"pane": pane,
		"glass": glass_mat,
		"frame": ImageTexture.create_from_image(Image.load_from_file(assets + a["path"])),
		"mask": ImageTexture.create_from_image(Image.load_from_file(assets + a["mask"])),
		# The frame with its arch's head open, for a window set at the table (pl-0z9.4).
		"head": ImageTexture.create_from_image(Image.load_from_file(assets + a.get("head", a["path"]))),
		"origin": Vector2(a["params"]["origin"][0], a["params"]["origin"][1]),
		"radius": float(a["params"]["star_radius_px"]) * float(a["params"]["px_per_m"]) / float(a["params"]["reference_px_per_m"]),
	}


## Draw the design into the hall's east windows: at the glass's origin and scale, kept inside
## the arches, the frame over it (as the core's render_glass), on the GPU; the pane's texture
## colours the light through it in every surface's shader, so the light follows. `window`: -1
## all of them, or one by its place north to south (pl-0z9.2), the rest keeping their glass.
func set_in_windows(window: int = -1) -> void:
	if _windows.is_empty():
		return
	var frame: ImageTexture = _windows["frame"]
	var size := Vector2i(frame.get_size())
	var pattern_vp := _viewport(size)
	var pattern := _drawer(pattern_vp, _windows["radius"])
	pattern.origin = _windows["origin"]
	pattern.design_override = design.duplicate()
	pattern.design_override["construction"] = false
	# The core supplies finite strapwork patches. Draw once at full detail and
	# let the compositor mirror the centre across the panel at the chosen scale.
	var strapwork: bool = design["tiling"] in [GIRIH, DARB]
	if strapwork:
		pattern.design_override["scale"] = 1.0
	if _glass_vp:
		_glass_vp.queue_free()
	_glass_vp = _viewport(size)
	_glass_vp.transparent_bg = true
	var compose := TextureRect.new()
	compose.texture = pattern_vp.get_texture()
	var sm := ShaderMaterial.new()
	sm.shader = load("res://window_compose.gdshader")
	if strapwork:
		sm.set_shader_parameter("patch_centre", pattern.origin)
		sm.set_shader_parameter("patch_radius", pattern.radius * 5.0)
		sm.set_shader_parameter("patch_scale", design["scale"])
	sm.set_shader_parameter("mask", _windows["mask"])
	sm.set_shader_parameter("frame", _windows["head"])  # what's set fills the arch's head too
	var strips: Array = _windows["strips"]
	var now: Texture2D = _windows["glass"].get_shader_parameter("glass") if _windows["glass"] else null
	if window >= 0 and window < strips.size() and now:
		sm.set_shader_parameter("base", now)
		sm.set_shader_parameter("u0", float(strips[window]["u0"]))
		sm.set_shader_parameter("u1", float(strips[window]["u1"]))
	compose.material = sm
	_glass_vp.add_child(compose)
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var image := _glass_vp.get_texture().get_image()
	pattern_vp.queue_free()
	image.generate_mipmaps()
	_window_glass(ImageTexture.create_from_image(image))
	# This visit's windows are known to the niche's watch whether or not they're kept.
	record = kept(record, sentence(window, design["tiling"], design["angle"], design["palette"], design.get("scale", 1.0)))
	if record_path != "":
		_save_record()
	windows_set.emit()
	var where: String = "all the east windows" if window < 0 else (WINDOW_NAMES[window] if window < WINDOW_NAMES.size() else "window %d" % (window + 1))
	print("PL drafting: set %s at %.1f° (%s) in %s" % [design["tiling"], design["angle"], design["palette"], where])


## Keep the windows set from now on in `path`, and set again the ones kept there before. What
## doesn't read as a sentence, or names a tiling or palette this build hasn't, is let go.
func restore(path: String) -> void:
	drawn_path = path.get_basename() + "-drawn.json"
	await _restore_windows(path)
	# The board opens on the design last drawn, as the lantern shows it.
	var d := load_drawn(drawn_path)
	if d.is_empty():
		d = opening
	choose(d["tiling"], d["angle"], d["palette"], d["scale"])


func _restore_windows(path: String) -> void:
	record_path = path
	if _windows.is_empty() or not FileAccess.file_exists(path):
		return
	var kept_before: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not kept_before is Array:
		push_warning("the windows kept in %s don't read as a list; starting afresh" % path)
		return
	restoring = true
	for s in kept_before:
		var said := parse_sentence(str(s))
		var kind: String = said.get("tiling", "")
		var known: bool = data["tilings"].has(kind) or kind in [PENROSE, GIRIH] or (kind == DARB and data.has("darb"))
		if not known or not data["palettes"].has(said["palette"]) or said["window"] >= (_windows["strips"] as Array).size():
			push_warning("let go of the window kept as %s" % s)
			continue
		choose(said["tiling"], said["angle"], said["palette"], said["scale"])
		await set_in_windows(said["window"])
	restoring = false


func _save_record() -> void:
	DirAccess.make_dir_recursive_absolute(record_path.get_base_dir())
	var f := FileAccess.open(record_path, FileAccess.WRITE)
	if f == null:
		push_warning("the windows you set could not be kept in %s (%s)" % [record_path, error_string(FileAccess.get_open_error())])
		return
	f.store_string(JSON.stringify(record))


# --------------------------------------------------------------------------- the lantern


## "tiling:angle:palette:scale", as the web's drawnName.
static func drawn_name(d: Dictionary) -> String:
	return "%s:%s:%s:%s" % [d.get("tiling", ""), _two(float(d.get("angle", 0.0))), d.get("palette", ""), _two(float(d.get("scale", 1.0)))]


## The design kept at `path`, or {} if there is none, or it names a tiling or palette this build
## hasn't, or its numbers are out of the controls' range (as the web's loadDrawn).
func load_drawn(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not d is Dictionary:
		push_warning("the design kept in %s doesn't read; the table opens afresh" % path)
		return {}
	var tiling: Variant = d.get("tiling")
	var palette: Variant = d.get("palette")
	var angle: Variant = d.get("angle")
	var scale: Variant = d.get("scale", 1.0)
	if not (tiling is String and (data["tilings"].has(tiling) or tiling == PENROSE)):
		return {}
	if not (palette is String and data["palettes"].has(palette)):
		return {}
	if not (angle is float and angle >= 1.0 and angle <= 89.0 and scale is float and scale >= 0.3 and scale <= 1.0):
		return {}
	return {"tiling": tiling, "angle": angle, "palette": palette, "scale": scale}


## The pattern's radius on the lantern's strip: the windows' star size at the drawn scale,
## nudged to a whole number of repeats round the lantern (the web's stripRadius).
func _strip_radius(d: Dictionary, p: Dictionary) -> float:
	var scale := float(d.get("scale", 1.0))
	var radius := float(p["window_radius_px"]) * scale
	var tiling: Dictionary = data["tilings"].get(d["tiling"], {})
	if tiling.is_empty() or absf(float(tiling["a"][1])) > 1e-9:
		return radius / scale
	var unit := 0.0
	for s in tiling["shapes"]:
		unit = maxf(unit, float(s["circumradius"]))
	var period := Vector2(float(tiling["a"][0]), float(tiling["a"][1])).length() * radius / unit
	var width := float(p["strip"][0])
	var repeats := maxf(1.0, roundf(width / period))
	return radius * width / (repeats * period) / scale  # draw_pattern multiplies by the scale


## Render the answering sentence with the same wrapping rule as the table lamp.
func hub_shade(said: String, size: Vector2i, radius: float) -> Image:
	var d := parse_sentence(said)
	if d.is_empty() or not (data["tilings"].has(d.tiling) or d.tiling == PENROSE):
		return null
	if not data["palettes"].has(d.palette) or not (d.angle >= 1 and d.angle <= 89 and d.scale >= 0.3 and d.scale <= 1):
		return null
	d["construction"] = false
	var vp := _viewport(size)
	var drawer := _drawer(vp, _strip_radius(d, {"strip": [size.x], "window_radius_px": radius}))
	drawer.design_override = d
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	return vp.get_texture().get_image()


## The design on the board, as the lantern's glass (and kept), once the GPU has drawn it.
func _draw_lantern() -> void:
	if lantern == null or restoring or design["tiling"] in [GIRIH, DARB]:
		return
	lantern_design = {"tiling": design["tiling"], "angle": design["angle"], "palette": design["palette"], "scale": design.get("scale", 1.0)}
	if drawn_path != "":
		_save_drawn()
	if _lantern_vp == null:
		var strip: Array = lantern.params["strip"]
		_lantern_vp = _viewport(Vector2i(int(strip[0]), int(strip[1])))
		_lantern_drawer = _drawer(_lantern_vp, 70.0)
	_lantern_drawer.radius = _strip_radius(lantern_design, lantern.params)
	_lantern_drawer.design_override = lantern_design.duplicate()
	_lantern_drawer.design_override["construction"] = false
	_lantern_drawer.queue_redraw()
	_lantern_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	_lantern_n += 1
	var n := _lantern_n
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	if n != _lantern_n:
		return  # drawn again since: that one sets the glass
	var image := _lantern_vp.get_texture().get_image()
	image.generate_mipmaps()
	lantern.set_glass(ImageTexture.create_from_image(image))


func _save_drawn() -> void:
	DirAccess.make_dir_recursive_absolute(drawn_path.get_base_dir())
	var f := FileAccess.open(drawn_path, FileAccess.WRITE)
	if f == null:
		push_warning("the design you drew could not be kept in %s (%s)" % [drawn_path, error_string(FileAccess.get_open_error())])
		return
	f.store_string(JSON.stringify(lantern_design))


## Set windows as at the table, one after another: each a sentence, "east-3:4.8.8:62:Shiraz".
## For repeatable views (--glass).
func set_sentences(sentences: PackedStringArray) -> void:
	for s in sentences:
		var said := parse_sentence(s)
		if said.is_empty():
			push_warning("--glass %s: want a sentence, east-3:4.8.8:62:Shiraz" % s)
			continue
		choose(said["tiling"], said["angle"], said["palette"], said["scale"])
		await set_in_windows(said["window"])


## The hall's east windows glazed with `tex`: the glass itself, and the pane every surface's
## shader colours the sun by.
func _window_glass(tex: Texture2D) -> void:
	for m in _materials:
		(m as ShaderMaterial).set_shader_parameter("pane_glass_%d" % _windows["pane"], tex)
	if _windows["glass"]:
		(_windows["glass"] as ShaderMaterial).set_shader_parameter("glass", tex)


## Glaze the east windows with one of the built glass designs (a manifest id), for tours
## (pl-yd9): e.g. "hall-darb-i-imam-isfahan".
func set_window_glass(id: String) -> void:
	if _windows.is_empty() or not _assets_by_id.has(id):
		push_warning("no window glass %s" % id)
		return
	var image := Image.load_from_file(_assets_dir + _assets_by_id[id]["path"])
	image.generate_mipmaps()
	_window_glass(ImageTexture.create_from_image(image))


# --------------------------------------------------------------------------- sentences

# The hall's windows as sentences (docs/making-the-glass.md, pl-0z9.3), as the core's
# persia/sentences.py writes them: "east-3:6.6.6:30:Kashan" is the 3rd east window from the
# north ("east" alone: all of them), the tiling, the contact angle and the palette. A visit's
# record is the list that rebuilds the hall from its built glass, oldest first.
# tests/test_sentences.py holds these to the core's.
const ALL := "east"


## A number as the core writes it: two places at most, and 30, not 30.0.
static func _two(x: float) -> String:
	return String.num(snappedf(x, 0.01), 2).trim_suffix(".0")


## `window` from 0 at the northernmost; -1 all the east windows. `scale`: the stars' size
## relative to the glass's own, written only when it isn't 1 (pl-0z9.4).
static func sentence(window: int, tiling: String, angle: float, palette: String, scale: float = 1.0) -> String:
	var where := ALL if window < 0 else "%s-%d" % [ALL, window + 1]
	var said := "%s:%s:%s:%s" % [where, tiling, _two(angle), palette]
	return said if is_equal_approx(snappedf(scale, 0.01), 1.0) else "%s:%s" % [said, _two(scale)]


## {window, tiling, angle, palette, scale} (window -1 for all), or {} if it isn't a sentence.
static func parse_sentence(s: String) -> Dictionary:
	var p := s.split(":")
	if not p.size() in [4, 5] or "" in p or not p[2].is_valid_float():
		return {}
	var scale := 1.0
	if p.size() == 5:
		if not p[4].is_valid_float() or float(p[4]) <= 0.0:
			return {}
		scale = float(p[4])
	var window := -1
	if p[0] != ALL:
		var n := p[0].trim_prefix(ALL + "-")
		if not p[0].begins_with(ALL + "-") or not n.is_valid_int() or int(n) < 1:
			return {}
		window = int(n) - 1
	return {"window": window, "tiling": p[1], "angle": float(p[2]), "palette": p[3], "scale": scale}


## The record once `said` is set: it replaces what was said of its window before; said of all
## the windows, everything.
static func kept(record: Array, said: String) -> Array:
	var window: int = parse_sentence(said).get("window", -1)
	if window < 0:
		return [said]
	var out := record.filter(func(s: String) -> bool: return parse_sentence(s).get("window", -2) != window)
	out.append(said)
	return out


# --------------------------------------------------------------------------- drawing


static func _clamp01(x: float) -> float:
	return clampf(x, 0.0, 1.0)


## How far an item at `d` (0 middle, 1 edge) is through a stage from `a` to `b` at time `tt`.
static func _stage(tt: float, a: float, b: float, d: float, spread := 0.6) -> float:
	return _clamp01(_clamp01((tt - a) / (b - a)) * (1.0 + spread) - spread * d)


static func _jitter(c: Vector2, amount := 0.12) -> float:
	var s := sin(c.x * 12.9898 + c.y * 78.233) * 43758.5453
	return 1.0 - amount + 2.0 * amount * (s - floor(s))


static func _shade(hex: String, f: float, alpha := 1.0) -> Color:
	var c := Color(hex)
	return Color(clampf(c.r * f, 0, 1), clampf(c.g * f, 0, 1), clampf(c.b * f, 0, 1), alpha)


func draw_pattern(ci: CanvasItem, size: Vector2, d: Dictionary, radius: float, tt: float, o: Vector2) -> void:
	radius *= float(d.get("scale", 1.0))  # a sentence's scale: smaller stars, the same pattern
	var tiling: String = d["tiling"]
	var r1: float
	if tiling == GIRIH:
		r1 = float(data["girih"]["radius"])
	elif tiling == PENROSE:
		r1 = PENROSE_RADIUS
	elif tiling == DARB:
		r1 = DARB_RADIUS
	else:
		var top := 0
		for s in data["tilings"][tiling]["shapes"]:
			top = maxi(top, int(s["sides"]))
		for s in data["tilings"][tiling]["shapes"]:
			if int(s["sides"]) == top:
				r1 = float(s["circumradius"])
	var k := radius / r1
	# rect: what can be seen, a little grown so wide bands and strap ends at the edge still draw
	var pen := {"k": k, "o": o, "diag": (size / 2.0).length(), "rect": Rect2(Vector2.ZERO, size).grow(0.7 * k)}
	ci.draw_rect(Rect2(Vector2.ZERO, size), Color(data["lead"]))
	if tiling == GIRIH:
		_draw_strapwork(ci, _girih_work(), d, pen, tt)
	elif tiling == DARB:
		_draw_darb(ci, d, pen, tt)
	elif tiling == PENROSE:
		var hw := maxf(o.x, size.x - o.x) / k
		var hh := maxf(o.y, size.y - o.y) / k
		_draw_strapwork(ci, _penrose_work(hw, hh, float(d["angle"])), d, pen, tt)
	else:
		var tl: Dictionary = data["tilings"][tiling]
		var tiles := _tile_region(tl, -o.x / k, -(size.y - o.y) / k, (size.x - o.x) / k, o.y / k)
		_draw_hankin(ci, tiles, d, pen, tt)


static func _px(p: Vector2, pen: Dictionary) -> Vector2:
	return Vector2(pen["o"].x + p.x * pen["k"], pen["o"].y - p.y * pen["k"])


## Whether a tile (its vertices in pattern units) reaches into the drawing at all: the Darb-i
## Imam has two thousand small tiles and the sheet shows only some, and every command costs.
static func _seen(verts: Array, pen: Dictionary) -> bool:
	var box := Rect2(_px(verts[0], pen), Vector2.ZERO)
	for p in verts:
		box = box.expand(_px(p, pen))
	return box.intersects(pen["rect"], true)


static func _far(p: Vector2, pen: Dictionary) -> float:
	return minf(1.0, (p * pen["k"]).length() / pen["diag"])


static func _poly_px(pts: Array, pen: Dictionary) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p in pts:
		out.append(_px(p, pen))
	return out


static func _fill(ci: CanvasItem, pts: PackedVector2Array, c: Color, trusted := false) -> void:
	# Pieces from the core (girih's, the Darb-i Imam's) are valid polygons; the others are
	# checked first, as Godot logs an error for one it can't triangulate. The check costs:
	# thousands of pieces a frame while the Darb-i Imam is drawn.
	if pts.size() >= 3 and (trusted or not Geometry2D.triangulate_polygon(pts).is_empty()):
		ci.draw_colored_polygon(pts, c)


## Fills gathered into one triangle array. Each draw_colored_polygon is its own GPU polygon,
## made and freed every redraw; the Darb-i Imam's ~19 000 a frame grew Metal's wired memory by
## gigabytes during the film render. Triangulations are cached on the piece (shapes never change).
class Fills:
	var pts := PackedVector2Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()

	func add(piece: Dictionary, poly: PackedVector2Array, c: Color) -> void:
		if not piece.has("tri"):
			piece["tri"] = Geometry2D.triangulate_polygon(poly) if poly.size() >= 3 else PackedInt32Array()
		var tri: PackedInt32Array = piece["tri"]
		if tri.is_empty():
			return
		var base := pts.size()
		pts.append_array(poly)
		for _i in poly.size():
			cols.append(c)
		for t in tri:
			idx.append(base + t)

	## A stroke as a quad (smoothed by the viewport's MSAA, not by Godot's per-line feather).
	func line(a: Vector2, b: Vector2, c: Color, w: float, f := 1.0) -> void:
		if f <= 0.0:
			return
		b = a + (b - a) * minf(f, 1.0)
		var n := (b - a).orthogonal().normalized() * (w / 2.0)
		var base := pts.size()
		pts.append_array([a + n, b + n, b - n, a - n])
		cols.append_array([c, c, c, c])
		idx.append_array([base, base + 1, base + 2, base, base + 2, base + 3])

	func disc(p: Vector2, r: float, c: Color) -> void:
		var base := pts.size()
		pts.append(p)
		cols.append(c)
		for i in 12:
			pts.append(p + Vector2.from_angle(TAU * i / 12.0) * r)
			cols.append(c)
			idx.append_array([base, base + 1 + i, base + 1 + (i + 1) % 12])

	func draw(ci: CanvasItem) -> void:
		if not idx.is_empty():
			RenderingServer.canvas_item_add_triangle_array(ci.get_canvas_item(), idx, pts, cols)


static func _outline(ci: CanvasItem, pts: PackedVector2Array, c: Color, w: float) -> void:
	var closed := pts.duplicate()
	closed.append(pts[0])
	ci.draw_polyline(closed, c, w, true)


static func _part_line(ci: CanvasItem, a: Vector2, b: Vector2, f: float, c: Color, w: float) -> void:
	if f > 0.0:
		ci.draw_line(a, a + (b - a) * f, c, w, true)


func _draw_hankin(ci: CanvasItem, tiles: Array, d: Dictionary, pen: Dictionary, tt: float) -> void:
	var k: float = pen["k"]
	var pal: Array = data["palettes"][d["palette"]]
	var top := 0
	for tile in tiles:
		top = maxi(top, tile["sides"])
	var cells := []
	for tile in tiles:
		var star := hankin(tile["vertices"], float(d["angle"]))
		var rosette := []
		if tile["sides"] >= int(data["rosette_min_sides"]):
			var dv: Vector2 = star["inner"][0] - tile["center"]
			rosette = _regular(tile["center"], tile["sides"], 0.5 * dv.length(), atan2(dv.y, dv.x))
		cells.append({"tile": tile, "star": star, "rosette": rosette, "rank": 0 if tile["sides"] == top else 1, "far": _far(tile["center"], pen)})
	for c in cells:
		var f := _stage(tt, 0.58, 0.85, c["far"])
		if f <= 0.0:
			continue
		var fills: Array = [pal[0], pal[1], pal[2]] if c["rank"] == 0 else [pal[3], pal[2], pal[5]]
		var j := _jitter(c["tile"]["center"])
		_fill(ci, _poly_px(c["tile"]["vertices"], pen), _shade(fills[0], j, f))
		_fill(ci, _poly_px(_star_outline(c["star"]), pen), _shade(fills[1], j, f))
		if not c["rosette"].is_empty():
			_fill(ci, _poly_px(c["rosette"], pen), _shade(fills[2], j, f))
	var lead := Color(data["lead"])
	for c in cells:
		var l := _stage(tt, 0.8, 1.0, c["far"])
		if l <= 0.0:
			continue
		_outline(ci, _poly_px(c["tile"]["vertices"], pen), lead, 0.05 * k * l)
		_outline(ci, _poly_px(_star_outline(c["star"]), pen), lead, 0.08 * k * l)
		if not c["rosette"].is_empty():
			_outline(ci, _poly_px(c["rosette"], pen), lead, 0.06 * k * l)
	var pencil := 1.0 - _clamp01((tt - 0.85) / 0.15)
	if tt < 1.0 and pencil > 0.0:
		var pc := Color(PENCIL, pencil)
		var rc := Color(RAY, pencil)
		var w := maxf(1.0, 0.025 * k)
		for c in cells:
			var v: Array = c["tile"]["vertices"]
			var e := _stage(tt, 0.0, 0.18, c["far"])
			for i in v.size():
				_part_line(ci, _px(v[i], pen), _px(v[(i + 1) % v.size()], pen), e, pc, w)
			var m := _stage(tt, 0.15, 0.3, c["far"])
			if m > 0.0:
				for p in c["star"]["mids"]:
					ci.draw_circle(_px(p, pen), maxf(1.5, 0.04 * k) * m, pc)
			var r := _stage(tt, 0.28, 0.6, c["far"])
			var mids: Array = c["star"]["mids"]
			var inner: Array = c["star"]["inner"]
			var n := mids.size()
			for i in n:
				_part_line(ci, _px(mids[i], pen), _px(inner[i], pen), r, rc, w)
				_part_line(ci, _px(mids[i], pen), _px(inner[(i + n - 1) % n], pen), r, rc, w)
	if tt >= 1.0 and d["construction"]:
		var mid = null
		for c in cells:
			if c["rank"] == 0 and (mid == null or c["far"] < mid["far"]):
				mid = c
		if mid:
			_draw_construction(ci, mid["tile"]["vertices"], mid["star"], pen)


func _draw_construction(ci: CanvasItem, v: Array, star: Dictionary, pen: Dictionary) -> void:
	var k: float = pen["k"]
	var w := maxf(1.5, 0.03 * k)
	var pts := _poly_px(v, pen)
	for i in pts.size():
		ci.draw_dashed_line(pts[i], pts[(i + 1) % pts.size()], PENCIL, w, 0.12 * k)
	var mids: Array = star["mids"]
	var inner: Array = star["inner"]
	var n := mids.size()
	for i in n:
		ci.draw_line(_px(mids[i], pen), _px(inner[i], pen), RAY, w, true)
		ci.draw_line(_px(mids[i], pen), _px(inner[(i + n - 1) % n], pen), RAY, w, true)
	for m in mids:
		ci.draw_circle(_px(m, pen), maxf(2.5, 0.05 * k), PENCIL)
	var m0 := _px(mids[0], pen)
	var a0 := (_px(v[1], pen) - m0).angle()
	var a1 := (_px(inner[0], pen) - m0).angle()
	var turn := fposmod(a1 - a0 + PI, TAU) - PI
	ci.draw_arc(m0, 0.3 * k, a0, a0 + turn, 24, RAY, w, true)
	var am := a0 + turn / 2.0
	var font := ThemeDB.fallback_font
	ci.draw_string(font, m0 + Vector2(cos(am), sin(am)) * 0.45 * k - Vector2(0.08 * k, -0.08 * k), "θ", HORIZONTAL_ALIGNMENT_LEFT, -1, maxi(12, int(0.22 * k)), RAY)


func _draw_strapwork(ci: CanvasItem, g: Dictionary, d: Dictionary, pen: Dictionary, tt: float) -> void:
	var k: float = pen["k"]
	var pal: Array = data["palettes"][d["palette"]]
	var far := []
	var seen := []
	for tile in g["tiles"]:
		far.append(_far(_centroid(tile["vertices"]), pen))
		seen.append(_seen(tile["vertices"], pen))
	if tt < 1.0:
		var under := Fills.new()
		for i in g["tiles"].size():
			if not seen[i]:
				continue
			var f := _stage(tt, 0.0, 0.25, far[i]) * (1.0 - _stage(tt, 0.55, 0.85, far[i]))
			if f > 0.0:
				var tile: Dictionary = g["tiles"][i]
				under.add(tile, _poly_px(tile["vertices"], pen), Color(Color(pal[int(g["slots"].get(tile["kind"], 0))]), 0.35 * f))
		under.draw(ci)
	var fills := Fills.new()
	for r in g["regions"]:
		if not seen[r["tile"]]:
			continue
		var f := _stage(tt, 0.55, 0.85, far[r["tile"]])
		if f > 0.0:
			fills.add(r, _poly_px(r["polygon"], pen), _shade(pal[int(r["slot"])], float(r["jitter"]), f))
	fills.draw(ci)
	var lead := Color(data["lead"])
	var straps := Fills.new()
	for i in g["tiles"].size():
		var s := _stage(tt, 0.25, 0.6, far[i])
		var l := _stage(tt, 0.75, 1.0, far[i])
		if s <= 0.0 or not seen[i]:
			continue
		for strap in g["tiles"][i]["straps"]:
			var a := _px(strap[0], pen)
			var b := _px(strap[1], pen)
			if l < 1.0:
				straps.line(a, b, RAY, maxf(1.0, 0.03 * k), s)
			if l > 0.0:
				straps.line(a, b, lead, 0.09 * k * l)
				straps.disc(a, 0.045 * k * l, lead)
				straps.disc(b, 0.045 * k * l, lead)
	straps.draw(ci)
	var edges := 1.0 - _clamp01((tt - 0.85) / 0.15) if tt < 1.0 else (1.0 if d["construction"] else 0.0)
	if edges > 0.0:
		var c := Color(PENCIL, edges)
		var pencil := Fills.new()
		for i in g["tiles"].size():
			if not seen[i]:
				continue
			var v := _poly_px(g["tiles"][i]["vertices"], pen)
			var e := _stage(tt, 0.0, 0.25, far[i]) if tt < 1.0 else 1.0
			for j in v.size():
				if tt >= 1.0:
					ci.draw_dashed_line(v[j], v[(j + 1) % v.size()], c, maxf(1.0, 0.025 * k), 0.12 * k)
				else:
					pencil.line(v[j], v[(j + 1) % v.size()], c, maxf(1.0, 0.025 * k), e)
		pencil.draw(ci)


func _caption_for(tiling: String) -> String:
	if tiling == DARB:
		return CAPTIONS["darb"]
	if tiling == GIRIH:
		return CAPTIONS["girih"]
	return CAPTIONS["penrose"] if tiling == PENROSE else CAPTIONS["hankin"]


var _darb_cache := {}


## The Darb-i Imam's small tiles (pl-1gd) placed from their kinds' templates, as the web's.
func _darb_work() -> Dictionary:
	if not _darb_cache.is_empty():
		return _darb_cache
	var g: Dictionary = data["darb"]
	var slots: Dictionary = data["girih_slots"]
	var tiles := []
	var regions := []
	for i in g["small"].size():
		var s: Array = g["small"][i]
		var kind: String = g["kinds"][int(s[0])]
		var tpl: Dictionary = g["templates"][kind]
		var xf := Transform2D(float(s[3]), Vector2(s[1], s[2]))
		var verts := []
		for p in tpl["vertices"]:
			verts.append(xf * _v(p))
		var straps := []
		for st in tpl["straps"]:
			straps.append([xf * _v(st[0]), xf * _v(st[1])])
		tiles.append({"kind": kind, "vertices": verts, "straps": straps})
		var m := Vector2.ZERO
		for p in verts:
			m += p / verts.size()
		var j := _jitter(m * 50.0 / float(g["ratio"]))
		for r in tpl["regions"]:
			var poly := []
			for p in r["polygon"]:
				poly.append(xf * _v(p))
			regions.append({"tile": i, "slot": int(slots["ground"]) if r["ground"] else int(slots[kind]), "jitter": 1.0 if r["ground"] else j, "polygon": poly})
	var large := []
	for t in g["large"]:
		var straps := []
		for st in t["straps"]:
			straps.append([_v(st[0]), _v(st[1])])
		large.append({"vertices": _vs(t["vertices"]), "straps": straps})
	_darb_cache = {"tiles": tiles, "regions": regions, "slots": slots, "large": large, "trusted": true}
	return _darb_cache


## Girih within girih: the large tiles laid out and their straps drawn first, then the small
## girih worked inside them, and the large straps going on over it as wide bands.
func _draw_darb(ci: CanvasItem, d: Dictionary, pen: Dictionary, tt: float) -> void:
	var k: float = pen["k"]
	var w := _darb_work()
	var fade := 1.0 - _clamp01((tt - 0.85) / 0.15) if tt < 1.0 else 0.0
	var small := 1.0 if tt >= 1.0 else _clamp01((tt - 0.3) / 0.7)
	if small > 0.0:
		var plain := d.duplicate()
		plain["construction"] = false
		_draw_strapwork(ci, w, plain, pen, small)
	var far := []
	for tile in w["large"]:
		far.append(_far(_centroid(tile["vertices"]), pen))
	if fade > 0.0:
		var width := maxf(1.5, 0.06 * k)
		for i in w["large"].size():
			var tile: Dictionary = w["large"][i]
			var v := _poly_px(tile["vertices"], pen)
			var e := _stage(tt, 0.0, 0.15, far[i])
			for j in v.size():
				_part_line(ci, v[j], v[(j + 1) % v.size()], e, Color(PENCIL, fade), width)
			var s := _stage(tt, 0.1, 0.3, far[i])
			for st in tile["straps"]:
				_part_line(ci, _px(st[0], pen), _px(st[1], pen), s, Color(RAY, fade), width)
	var band := Color(data["palettes"][d["palette"]][3])
	for pass_ in [[Color(data["lead"]), 0.63 * k], [band, 0.45 * k]]:
		for i in w["large"].size():
			var b := 1.0 if tt >= 1.0 else _stage(tt, 0.85, 1.0, far[i])
			if b <= 0.0:
				continue
			for st in w["large"][i]["straps"]:
				var a := _px(st[0], pen)
				var q := _px(st[1], pen)
				var c: Color = pass_[0]
				ci.draw_line(a, q, Color(c, b), pass_[1], true)
				ci.draw_circle(a, pass_[1] / 2.0, Color(c, b))
				ci.draw_circle(q, pass_[1] / 2.0, Color(c, b))
	if tt >= 1.0 and d["construction"]:
		for tile in w["large"]:
			var v := _poly_px(tile["vertices"], pen)
			for j in v.size():
				ci.draw_dashed_line(v[j], v[(j + 1) % v.size()], PENCIL, maxf(1.5, 0.06 * k), 0.4 * k)


func _girih_work() -> Dictionary:
	var g: Dictionary = data["girih"]
	if g.has("_work"):
		return g["_work"]
	var tiles := []
	for tile in g["tiles"]:
		var straps := []
		for s in tile["straps"]:
			straps.append([_v(s[0]), _v(s[1])])
		tiles.append({"kind": tile["kind"], "vertices": _vs(tile["vertices"]), "straps": straps})
	var regions := []
	for r in g["regions"]:
		regions.append({"tile": int(r["tile"]), "slot": int(r["slot"]), "jitter": float(r["jitter"]), "polygon": _vs(r["polygon"])})
	g["_work"] = {"tiles": tiles, "regions": regions, "slots": data["girih_slots"], "trusted": true}
	return g["_work"]


var _penrose_cache := {}


func _penrose_work(hw: float, hh: float, angle: float) -> Dictionary:
	var key := "%.3f %.3f %.2f" % [hw, hh, angle]
	if _penrose_cache.has(key):
		return _penrose_cache[key]
	var slots: Dictionary = data["penrose"]["slots"]
	var out := {"tiles": [], "regions": [], "slots": slots}
	var rhombs := penrose_patch(hw, hh)
	for i in rhombs.size():
		var rh: Dictionary = rhombs[i]
		var hp := hankin_paths(rh["vertices"], angle)
		out["tiles"].append({"kind": rh["kind"], "vertices": rh["vertices"], "straps": hp["segments"]})
		var j := _jitter(_centroid(rh["vertices"]) * 50.0)
		for piece in split_tile(rh["vertices"], hp["paths"]):
			out["regions"].append({"tile": i, "slot": int(slots["ground"]) if piece["ground"] else int(slots[rh["kind"]]), "jitter": 1.0 if piece["ground"] else j, "polygon": piece["ring"]})
	if _penrose_cache.size() > 8:
		_penrose_cache.clear()
	_penrose_cache[key] = out
	return out


# --------------------------------------------------------------------------- geometry (the core's, ported)


static func _v(a: Array) -> Vector2:
	return Vector2(a[0], a[1])


static func _vs(a: Array) -> Array:
	var out := []
	for p in a:
		out.append(Vector2(p[0], p[1]))
	return out


static func _regular(c: Vector2, sides: int, r: float, start: float) -> Array:
	var out := []
	for i in sides:
		var a := start + TAU * i / sides
		out.append(c + Vector2(cos(a), sin(a)) * r)
	return out


static func _signed_area(v: Array) -> float:
	var s := 0.0
	for i in v.size():
		s += (v[i] as Vector2).cross(v[(i + 1) % v.size()])
	return s / 2.0


static func _centroid(pts: Array) -> Vector2:
	var a := 0.0
	var c := Vector2.ZERO
	for i in pts.size():
		var p: Vector2 = pts[i]
		var q: Vector2 = pts[(i + 1) % pts.size()]
		var x := p.cross(q)
		a += x
		c += (p + q) * x
	a /= 2.0
	if absf(a) < 1e-15:
		var m := Vector2.ZERO
		for p in pts:
			m += p
		return m / pts.size()
	return c / (6.0 * a)


## Hankin's star for a convex polygon (persia/hankin.py `hankin`): its edges' midpoints, and
## where the rays from edges i and i+1 meet.
static func hankin(pts: Array, angle: float) -> Dictionary:
	var n := pts.size()
	var c := _centroid(pts)
	var th := deg_to_rad(angle)
	var co := cos(th)
	var si := sin(th)
	var mids := []
	var edges := []
	var normals := []
	for i in n:
		var p: Vector2 = pts[i]
		var q: Vector2 = pts[(i + 1) % n]
		mids.append((p + q) / 2.0)
		var e := (q - p).normalized()
		edges.append(e)
		var nrm := Vector2(-e.y, e.x)
		if nrm.dot(c - mids[i]) < 0:
			nrm = -nrm
		normals.append(nrm)
	var inner := []
	for i in n:
		var k := (i + 1) % n
		var u: Vector2 = co * edges[i] + si * normals[i]
		var v: Vector2 = -co * edges[k] + si * normals[k]
		var d := u.cross(v)
		if absf(d) < 1e-9:
			inner.append((mids[i] + mids[k]) / 2.0)
		else:
			var tt: float = (mids[k] - mids[i]).cross(v) / d
			inner.append(mids[i] + u * tt)
	return {"mids": mids, "inner": inner}


static func _star_outline(s: Dictionary) -> Array:
	var out := []
	for i in s["mids"].size():
		out.append(s["mids"][i])
		out.append(s["inner"][i])
	return out


## The Hankin stars draw_pattern makes for a design at `radius` round its largest polygons,
## centred at `o`, on a canvas of `size`, in the order the core's star_pattern makes them; none
## for the strapwork patterns (girih, Penrose, the Darb-i Imam). For light falling through them
## (pl-0z9.4): each {"outline": PackedVector2Array, "centre", "points": its tile's sides,
## "edge": the tiles' edge, px}.
static func stars_in(draft: Dictionary, d: Dictionary, radius: float, o: Vector2, size: Vector2) -> Array:
	var tiling: String = d["tiling"]
	if tiling in [GIRIH, PENROSE, DARB] or not draft["tilings"].has(tiling):
		return []
	var tl: Dictionary = draft["tilings"][tiling]
	var top := 0
	var r1 := 1.0
	for s in tl["shapes"]:
		if int(s["sides"]) > top:
			top = int(s["sides"])
			r1 = float(s["circumradius"])
	var k := radius * float(d.get("scale", 1.0)) / r1
	var pen := {"k": k, "o": o}
	var out := []
	for tile in _tile_region(tl, -o.x / k, -(size.y - o.y) / k, (size.x - o.x) / k, o.y / k):
		var star := hankin(tile["vertices"], float(d["angle"]))
		out.append({"outline": _poly_px(_star_outline(star), pen), "centre": _px(tile["center"], pen), "points": tile["sides"], "edge": k})
	return out


## Every whole tile overlapping the rectangle (core/tilings.py `tile_region`), unit edge.
static func _tile_region(t: Dictionary, x0: float, y0: float, x1: float, y1: float) -> Array:
	var a := _v(t["a"])
	var b := _v(t["b"])
	var det := a.cross(b)
	var margin := 0.0
	for s in t["shapes"]:
		margin = maxf(margin, float(s["circumradius"]) + _v(s["offset"]).length())
	var ij := []
	for p in [Vector2(x0 - margin, y0 - margin), Vector2(x1 + margin, y0 - margin), Vector2(x0 - margin, y1 + margin), Vector2(x1 + margin, y1 + margin)]:
		ij.append(Vector2(p.cross(b) / det, a.cross(p) / det))
	var i0 := INF; var i1 := -INF; var j0 := INF; var j1 := -INF
	for q in ij:
		i0 = minf(i0, q.x); i1 = maxf(i1, q.x); j0 = minf(j0, q.y); j1 = maxf(j1, q.y)
	var out := []
	for i in range(int(floor(i0)) - 1, int(ceil(i1)) + 2):
		for j in range(int(floor(j0)) - 1, int(ceil(j1)) + 2):
			for s in t["shapes"]:
				var c := a * i + b * j + _v(s["offset"])
				var v := _regular(c, int(s["sides"]), float(s["circumradius"]), float(s["start_angle"]))
				var lo := Vector2(INF, INF)
				var hi := Vector2(-INF, -INF)
				for p in v:
					lo = lo.min(p); hi = hi.max(p)
				if hi.x <= x0 or lo.x >= x1 or hi.y <= y0 or lo.y >= y1:
					continue
				out.append({"sides": int(s["sides"]), "center": c, "vertices": v})
	return out


## Penrose rhombs meeting ±hw by ±hh round the sun's centre (persia/penrose.py `patch`).
static func penrose_patch(hw: float, hh: float) -> Array:
	var reach := Vector2(hw, hh).length() + 2.0
	var n := int(ceil(log(reach) / log(PHI)))
	var radius := pow(PHI, n)
	var tris := []
	for i in 10:
		var b := Vector2.from_angle((2 * i - 1) * PI / 10.0) * radius
		var c := Vector2.from_angle((2 * i + 1) * PI / 10.0) * radius
		if i % 2 == 0:
			var sw := b; b = c; c = sw
		tris.append(["thin", Vector2.ZERO, b, c])
	for k in n:
		var next := []
		for tr in tris:
			var a: Vector2 = tr[1]; var b: Vector2 = tr[2]; var c: Vector2 = tr[3]
			if tr[0] == "thin":
				var p := a + (b - a) / PHI
				next.append(["thin", c, p, b]); next.append(["thick", p, c, a])
			else:
				var q := b + (a - b) / PHI
				var r := b + (c - b) / PHI
				next.append(["thick", r, c, a]); next.append(["thick", q, r, b]); next.append(["thin", r, q, a])
		var m := 2.0 * pow(PHI, n - k - 1)
		tris = next.filter(func(tr: Array) -> bool:
			var lo := (tr[1] as Vector2).min(tr[2]).min(tr[3])
			var hi := (tr[1] as Vector2).max(tr[2]).max(tr[3])
			return hi.x >= -hw - m and lo.x <= hw + m and hi.y >= -hh - m and lo.y <= hh + m)
	var seen := {}
	var out := []
	for tr in tris:
		var a: Vector2 = tr[1]; var b: Vector2 = tr[2]; var c: Vector2 = tr[3]
		var d := b + c - a
		var centre := (a + d) / 2.0
		var key := "%d,%d" % [roundi(centre.x * 1e6), roundi(centre.y * 1e6)]
		if seen.has(key):
			continue
		seen[key] = true
		var v := [a, b, d, c]
		if _signed_area(v) < 0:
			v.reverse()
		var lo: Vector2 = v[0]; var hi: Vector2 = v[0]
		for p in v:
			lo = lo.min(p); hi = hi.max(p)
		if hi.x >= -hw and lo.x <= hw and hi.y >= -hh and lo.y <= hh:
			out.append({"kind": tr[0], "vertices": v})
	return out


## Hankin's construction for a convex polygon, irregular ones too (persia/hankin.py
## `hankin_segments`): straps as paths from the boundary to the boundary, and as the core's
## segments in its order.
static func hankin_paths(v: Array, angle: float) -> Dictionary:
	var n := v.size()
	var th := deg_to_rad(angle)
	var co := cos(th)
	var si := sin(th)
	var sign := 1.0 if _signed_area(v) > 0 else -1.0
	var mids := []; var edges := []; var normals := []
	for k in n:
		mids.append(((v[k] as Vector2) + v[(k + 1) % n]) / 2.0)
		var e: Vector2 = ((v[(k + 1) % n] as Vector2) - v[k]).normalized()
		edges.append(e)
		normals.append(Vector2(-sign * e.y, sign * e.x))
	var rays := []
	for k in n:
		rays.append([k, mids[k], co * edges[k] + si * normals[k]])
	for k in n:
		rays.append([k, mids[k], -co * edges[k] + si * normals[k]])
	var cands := []
	for i in rays.size():
		var p: Vector2 = rays[i][1]; var u: Vector2 = rays[i][2]
		for j in range(i + 1, rays.size()):
			if rays[i][0] == rays[j][0]:
				continue
			var q: Vector2 = rays[j][1]; var w: Vector2 = rays[j][2]
			var d := u.cross(w)
			var gap := q - p
			if absf(d) < 1e-12:
				if absf(gap.cross(u)) < 1e-9 and u.dot(w) < 0 and gap.dot(u) > 0:
					cands.append([gap.length(), i, j, (p + q) / 2.0])
				continue
			var tt := gap.cross(w) / d
			var s := gap.cross(u) / d
			if tt <= 1e-7 or s <= 1e-7:
				continue
			var x := p + u * tt
			var inside := true
			for k in n:
				if sign * ((v[(k + 1) % n] as Vector2) - v[k]).cross(x - v[k]) < -EPS:
					inside = false
					break
			if inside:
				cands.append([tt + s, i, j, x])
	# Shortest first; ties (in single precision, near-ties too) in the order found, as the
	# core's stable sort leaves them (Godot's sort isn't stable).
	cands.sort_custom(func(a: Array, b: Array) -> bool:
		if absf(a[0] - b[0]) > EPS:
			return a[0] < b[0]
		return a[1] < b[1] or (a[1] == b[1] and a[2] < b[2]))
	var used := {}
	var paths := []
	var segments := []
	for cand in cands:
		var i: int = cand[1]; var j: int = cand[2]
		if used.has(i) or used.has(j):
			continue
		used[i] = true; used[j] = true
		paths.append([rays[i][1], cand[3], rays[j][1]])
		segments.append([rays[i][1], cand[3]]); segments.append([rays[j][1], cand[3]])
	for i in rays.size():
		if used.has(i):
			continue
		var p: Vector2 = rays[i][1]; var u: Vector2 = rays[i][2]
		var best := INF
		for k in n:
			var a: Vector2 = v[k]
			var e: Vector2 = (v[(k + 1) % n] as Vector2) - a
			var d := u.cross(e)
			if absf(d) < 1e-12:
				continue
			var tt := (a - p).cross(e) / d
			var s := (a - p).cross(u) / d
			if tt > 1e-6 and s >= -1e-9 and s <= 1.0 + 1e-9:
				best = minf(best, tt)
		if best < INF:
			paths.append([p, p + u * best])
			segments.append([p, p + u * best])
	return {"paths": paths, "segments": segments}


static func _on_segment(p: Vector2, a: Vector2, b: Vector2, tol := EPS) -> bool:
	var ab := b - a
	var l := ab.length()
	if l < 1e-12:
		return p.distance_to(a) < tol
	var tt := (p - a).dot(ab) / (l * l)
	return tt >= -tol and tt <= 1.0 + tol and absf(ab.cross(p - a)) / l < tol


## A convex tile cut by its straps into the pieces they enclose (girih.tile_regions): the
## tile's edges and the straps noded where they meet or cross, each bounded face walked round;
## a piece is ground when part of its outline runs along the tile's edge.
static func split_tile(v: Array, paths: Array) -> Array:
	var segs := []
	for k in v.size():
		segs.append([v[k], v[(k + 1) % v.size()]])
	for path in paths:
		for i in path.size() - 1:
			segs.append([path[i], path[i + 1]])
	var cuts := []
	for i in segs.size():
		var a: Vector2 = segs[i][0]; var b: Vector2 = segs[i][1]
		var ab := b - a
		var len2 := ab.length_squared()
		var ts := [0.0, 1.0]
		for j in segs.size():
			if i == j:
				continue
			var c: Vector2 = segs[j][0]; var dd: Vector2 = segs[j][1]
			var cd := dd - c
			var den := ab.cross(cd)
			if absf(den) > 1e-12:
				var tt := (c - a).cross(cd) / den
				var u := (c - a).cross(ab) / den
				if tt > -EPS and tt < 1.0 + EPS and u > -EPS and u < 1.0 + EPS:
					ts.append(tt)
			for q in [c, dd]:
				if _on_segment(q, a, b):
					ts.append((q - a).dot(ab) / len2)
		cuts.append(ts)
	var pts := []
	var id := func(p: Vector2) -> int:
		for k in pts.size():
			if (pts[k] as Vector2).distance_to(p) < EPS:
				return k
		pts.append(p)
		return pts.size() - 1
	var adj := {}
	for i in segs.size():
		var a: Vector2 = segs[i][0]; var b: Vector2 = segs[i][1]
		var ts: Array = cuts[i].map(func(x: float) -> float: return clampf(x, 0.0, 1.0))
		ts.sort()
		for k in ts.size() - 1:
			if ts[k + 1] - ts[k] < EPS:
				continue
			var p: int = id.call(a + (b - a) * ts[k])
			var q: int = id.call(a + (b - a) * ts[k + 1])
			if p == q:
				continue
			if not adj.has(p): adj[p] = {}
			if not adj.has(q): adj[q] = {}
			adj[p][q] = true
			adj[q][p] = true
	var sorted := {}
	for p in adj:
		var qs: Array = adj[p].keys()
		qs.sort_custom(func(x: int, y: int) -> bool: return ((pts[x] as Vector2) - pts[p]).angle() < ((pts[y] as Vector2) - pts[p]).angle())
		sorted[p] = qs
	var done := {}
	var rings := []
	for p0 in sorted:
		for q0 in sorted[p0]:
			if done.has(Vector2i(p0, q0)):
				continue
			var ring := []
			var p: int = p0
			var q: int = q0
			var guard := 0
			while guard < 1000 and not done.has(Vector2i(p, q)):
				guard += 1
				done[Vector2i(p, q)] = true
				ring.append(pts[p])
				var around: Array = sorted[q]
				var back := around.find(p)
				var nxt: int = around[(back - 1 + around.size()) % around.size()]
				p = q
				q = nxt
			if _signed_area(ring) > 1e-12:
				rings.append(ring)
	var out := []
	for ring in rings:
		var ground := false
		for i in ring.size():
			var p: Vector2 = ring[i]
			var q: Vector2 = ring[(i + 1) % ring.size()]
			if p.distance_to(q) <= 1e-4:
				continue
			for k in v.size():
				if _on_segment(p, v[k], v[(k + 1) % v.size()]) and _on_segment(q, v[k], v[(k + 1) % v.size()]):
					ground = true
		out.append({"ring": ring, "ground": ground})
	return out


## The port against the core's reference stars (every tiling's polygons at four angles).
func port_error() -> float:
	var worst := 0.0
	for r in data["reference"]:
		var s: Dictionary = data["tilings"][r["tiling"]]["shapes"][int(r["shape"])]
		var star := hankin(_regular(_v(s["offset"]), int(s["sides"]), float(s["circumradius"]), float(s["start_angle"])), float(r["angle"]))
		for i in star["mids"].size():
			worst = maxf(worst, (star["mids"][i] as Vector2).distance_to(_v(r["midpoints"][i])))
			worst = maxf(worst, (star["inner"][i] as Vector2).distance_to(_v(r["inner"][i])))
	return worst


## The Penrose port against the core's: a small patch's rhombs, and some rhombs' straps and
## pieces at four angles.
func penrose_error() -> float:
	var ref: Dictionary = data["penrose"]["reference"]
	var mine := penrose_patch(float(ref["half"][0]), float(ref["half"][1]))
	if mine.size() != ref["rhombs"].size():
		return INF
	var theirs := []
	for r in ref["rhombs"]:
		theirs.append([r["kind"], _centroid(_vs(r["vertices"]))])
	for r in mine:
		var c := _centroid(r["vertices"])
		var best := INF
		for x in theirs:
			if x[0] == r["kind"]:
				best = minf(best, c.distance_to(x[1]))
		if best > 2e-3:
			return INF
	var worst := 0.0
	for s in ref["straps"]:
		var hp := hankin_paths(_vs(s["vertices"]), float(s["angle"]))
		if hp["segments"].size() != s["segments"].size():
			return INF
		for seg in hp["segments"]:  # as a set: near-ties may come in another order
			var best := INF
			for theirs_seg in s["segments"]:
				best = minf(best, maxf((seg[0] as Vector2).distance_to(_v(theirs_seg[0])), (seg[1] as Vector2).distance_to(_v(theirs_seg[1]))))
			worst = maxf(worst, best)
		var pieces := []
		for x in split_tile(_vs(s["vertices"]), hp["paths"]):
			pieces.append([absf(_signed_area(x["ring"])), 1 if x["ground"] else 0])
		pieces.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
		if pieces.size() != s["regions"].size():
			return INF
		for i in pieces.size():
			worst = maxf(worst, absf(pieces[i][0] - float(s["regions"][i][0])))
			if pieces[i][1] != int(s["regions"][i][1]):
				return INF
	return worst
