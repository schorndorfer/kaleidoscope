# The Book in the hub (pl-eg7.3): a Divan of Hafez open on a plain wooden lectern (not a rahl,
# which belongs to the Qur'an; docs/expert-review.md). Its pages are the core's manuscript
# pages (book/page-*.png, persia/manuscript.py) with the text (book/divan.json, ghazals copied
# from the Qazvini–Ghani edition) laid into the boxes pages.json gives, in Noto Nastaliq, each
# page drawn once into a texture. A Persian book reads right to left: a spread's right page
# comes first, and turning a page lifts the left-hand leaf and lays it over onto the right.
# The pages take the lamp's light like every surface in the hub (book_page.gdshader).
# Bell's English (divan.json, pl-eg7.5) is never written on the pages: the book says which
# ghazals the open spread holds (spread_shown), and the hub shows her version beside it.
extends Node3D

## The open spread changed: the numbers of the ghazals on its two pages, in reading order.
signal spread_shown(ghazals: Array)

const TILT := deg_to_rad(28.0)  # the lectern's slope toward the reader
const TURN_SECONDS := 1.1
const INK := Color("#1d1712")
const RUBRIC := Color("#b23a2c")  # a ghazal's heading, in red as manuscripts mark one
const READER := Color(1.0, 0.82, 0.58) * 0.06  # the reading lamp's warm intensity, W/sr

var pages: Array[Texture2D] = []  # in reading order: spread k's right page is 2k, its left 2k+1
var spread := 0
var english := {}  # ghazal number -> Bell's version ({bell_number, stanzas})
# What's been found in the worlds (pl-0z9.4): a ghazal the divan marks found_by one of these
# ("niche") is in the Book only once found. Set before build.
var found: Array = []
var translation := {}  # the edition Bell's English comes from
var _spread_ghazals: Array = []  # per spread, the ghazals on its pages
var turning := 0  # +1 forward, -1 back, 0 still
var t := 0.0  # the turning leaf: 0 lying on the left, 1 on the right
var materials: Array[ShaderMaterial] = []
var _left: ShaderMaterial
var _right: ShaderMaterial
var _leaf: ShaderMaterial
var _leaf_mesh: MeshInstance3D
var _size := Vector2(0.22, 0.32)
var _lamp := {}
var _reader: Node3D


## Build the lectern and the book; `book_dir` holds its pages and
## text, `lamp` the hub lamp's shader parameters.
func build(book_dir: String, lamp: Dictionary) -> void:
	_lamp = lamp
	var layout: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(book_dir + "pages.json"))
	var divan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(book_dir + "divan.json"))
	var font := FontFile.new()
	font.load_dynamic_font(ProjectSettings.globalize_path("res://fonts/NotoNastaliqUrdu-Regular.ttf"))
	var size_m: Array = layout["opening-right"]["size_m"]
	_size = Vector2(size_m[0], size_m[1])

	# The text, flowed into pages: the opening page first (title and couplets), then text pages
	# alternating right and left. A ghazal starts on a fresh page if its heading and two couplets
	# wouldn't fit, and a book has an even number of pages.
	var flow := []  # one entry per page: {"kind": layout key, "rows": [...], "title": String}
	var page := {"kind": "opening-right", "rows": [], "title": "دیوان حافظ"}
	translation = divan.get("translation", {})
	for g in divan["ghazals"]:
		if g.has("found_by") and not found.has(g["found_by"]):
			continue  # not found yet: not in the Book
		var number := int(g["number"])
		if g.has("english"):
			english[number] = g["english"]
		var rows: Array = [{"heading": "غزل %s" % _persian_digits(number), "ghazal": number}]
		for c in g["couplets"]:
			rows.append({"couplet": c, "ghazal": number})
		for i in range(rows.size()):
			var room: int = _rows(layout, page["kind"]) - page["rows"].size()
			if i == 0 and room < 3 and not page["rows"].is_empty():
				flow.append(page)
				page = {"kind": _next_kind(flow.size()), "rows": [], "title": ""}
			elif room <= 0:
				flow.append(page)
				page = {"kind": _next_kind(flow.size()), "rows": [], "title": ""}
			page["rows"].append(rows[i])
	flow.append(page)
	if flow.size() % 2 == 1:
		flow.append({"kind": _next_kind(flow.size()), "rows": [], "title": ""})
	flow.append({"kind": _next_kind(flow.size()), "rows": [], "title": ""})  # the last spread: end
	flow.append({"kind": _next_kind(flow.size()), "rows": [], "title": ""})
	for p in flow:
		pages.append(await _draw_page(book_dir, layout, p, font))
	for k in range(flow.size() / 2):  # which ghazals each spread shows
		var on := []
		for p in [flow[2 * k], flow[2 * k + 1]]:
			for row in p["rows"]:
				if not on.has(row["ghazal"]):
					on.append(row["ghazal"])
		_spread_ghazals.append(on)

	# The lectern: a square base, a post, and a sloping top the book lies on.
	var wood := _wood()
	var base := CSGBox3D.new()
	base.size = Vector3(0.42, 0.04, 0.34)
	base.position = Vector3(0, 0.02, 0)
	base.material = wood
	add_child(base)
	var post := CSGBox3D.new()
	post.size = Vector3(0.07, 0.95, 0.07)
	post.position = Vector3(0, 0.5, 0)
	post.material = wood
	add_child(post)
	var top := Node3D.new()  # the sloping board; the book lies on it
	top.position = Vector3(0, 1.0, 0)
	top.rotation.x = TILT
	add_child(top)
	var board := CSGBox3D.new()
	board.size = Vector3(_size.x * 2 + 0.08, 0.025, _size.y + 0.06)
	board.position = Vector3(0, -0.0125, 0)
	board.material = wood
	top.add_child(board)
	var lip := CSGBox3D.new()  # the ledge that stops the book sliding off
	lip.size = Vector3(_size.x * 2 + 0.08, 0.035, 0.02)
	lip.position = Vector3(0, 0.005, _size.y / 2 + 0.035)
	lip.material = wood
	top.add_child(lip)
	var cover := CSGBox3D.new()  # the binding, a little larger than the pages
	cover.size = Vector3(_size.x * 2 + 0.02, 0.012, _size.y + 0.016)
	cover.position = Vector3(0, 0.006, 0)
	cover.material = _plain(Color(0.24, 0.09, 0.06), _lamp)
	top.add_child(cover)

	# The reading lamp: a small oil lamp at the head of the lectern, its flame lighting the pages.
	var oil := CSGCylinder3D.new()
	oil.radius = 0.035
	oil.height = 0.03
	oil.position = Vector3(-_size.x - 0.02, 0.03, -_size.y / 2 - 0.01)
	oil.material = _plain(Color(0.55, 0.4, 0.2), _lamp)
	top.add_child(oil)
	var flame := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.008
	sphere.height = 0.026
	flame.mesh = sphere
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.albedo_color = Color(1.0, 0.75, 0.4)
	flame.material_override = glow
	flame.position = oil.position + Vector3(0, 0.03, 0)
	flame.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	top.add_child(flame)
	_reader = flame
	_left = _page_material(lamp, false)
	_right = _page_material(lamp, false)
	_leaf = _page_material(lamp, true)
	for side in [-1, 1]:
		var m := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = _size
		m.mesh = plane
		m.position = Vector3(side * _size.x / 2, 0.013, 0)
		m.material_override = _left if side < 0 else _right
		top.add_child(m)
	_leaf_mesh = MeshInstance3D.new()
	var leaf := PlaneMesh.new()
	leaf.size = _size
	leaf.subdivide_width = 24  # enough to curl
	leaf.center_offset = Vector3(-_size.x / 2, 0, 0)  # from the spine (x = 0) to the left
	_leaf_mesh.mesh = leaf
	_leaf_mesh.position = Vector3(0, 0.014, 0)
	_leaf_mesh.material_override = _leaf
	_leaf_mesh.visible = false
	top.add_child(_leaf_mesh)
	for m in [_left, _right, _leaf]:
		m.set_shader_parameter("reader_position", _reader.global_position)
		m.set_shader_parameter("reader_color", Vector3(READER.r, READER.g, READER.b))
	_show()


## Turn to the next spread (+1) or back (-1), if there is one.
func turn(direction: int) -> void:
	if turning != 0:
		return
	var to := spread + direction
	if to < 0 or 2 * to + 1 >= pages.size():
		return
	turning = direction
	t = 0.0 if direction > 0 else 1.0
	# The leaf lifts from the left (forward) or the right (back); what's under it shows at once.
	var k := spread if direction > 0 else to
	_leaf.set_shader_parameter("front", pages[2 * k + 1])
	_leaf.set_shader_parameter("back", pages[2 * k + 2])
	if direction > 0:
		_left.set_shader_parameter("front", pages[2 * to + 1])
	else:
		_right.set_shader_parameter("front", pages[2 * to])
	_leaf.set_shader_parameter("leaf_turn", t)
	_leaf_mesh.visible = true


## Set the leaf part-way through a forward turn (for still shots): 0 to 1.
func hold(at: float) -> void:
	turn(1)
	turning = 0
	t = at
	_leaf.set_shader_parameter("leaf_turn", t)


func _process(delta: float) -> void:
	if turning == 0:
		return
	t += turning * delta / TURN_SECONDS
	_leaf.set_shader_parameter("leaf_turn", clampf(t, 0.0, 1.0))
	if t >= 1.0 or t <= 0.0:
		spread += turning
		turning = 0
		_leaf_mesh.visible = false
		_show()


func _show() -> void:
	_right.set_shader_parameter("front", pages[2 * spread])
	_left.set_shader_parameter("front", pages[2 * spread + 1])
	spread_shown.emit(ghazals_open())


## Everything found in every world and space, as world.gd keeps it (user://found/*.json).
static func found_kept(dir := "user://found/") -> Array:
	var out := []
	if not DirAccess.dir_exists_absolute(dir):  # nothing found yet, anywhere
		return out
	for name in DirAccess.get_files_at(dir):
		if name.ends_with(".json"):
			var kept: Variant = JSON.parse_string(FileAccess.get_file_as_string(dir.path_join(name)))
			for id in (kept if kept is Array else []):
				if not out.has(id):
					out.append(id)
	return out


## The ghazals in the Book, in reading order.
func ghazals() -> Array:
	var out := []
	for on in _spread_ghazals:
		for n in on:
			if not out.has(n):
				out.append(n)
	return out


## The ghazals on the open spread, in reading order.
func ghazals_open() -> Array:
	return _spread_ghazals[spread] if spread < _spread_ghazals.size() else []


## Bell's English for the ghazals on the open spread: one {title, text} per ghazal that has
## hers, in reading order.
func english_open() -> Array:
	var out := []
	for n in ghazals_open():
		if not english.has(n):
			continue
		var e: Dictionary = english[n]
		var stanzas := []
		for s in e["stanzas"]:
			stanzas.append("\n".join(s))
		out.append({"title": "Ghazal %d  ·  Bell's %s" % [n, e["bell_number"]], "text": "\n\n".join(stanzas)})
	return out


## Where Bell's English comes from, for its credit line.
func english_credit() -> String:
	return "Gertrude Bell, %s (%s). Her verse is loose, not couplet for couplet." % [
		translation.get("title", ""), translation.get("edition", "")
	]


func _rows(layout: Dictionary, kind: String) -> int:
	var n := 0
	for b in layout[kind]["boxes"]:
		if b["role"] == "hemistich" and b["side"] == "right":
			n += 1
	return n


func _next_kind(index: int) -> String:
	# Page 0 is the opening (a right page); after it, left and right alternate.
	return "text-left" if index % 2 == 1 else "text-right"


func _persian_digits(n: int) -> String:
	var digits := "۰۱۲۳۴۵۶۷۸۹"
	var out := ""
	for ch in str(n):
		out += digits[int(ch)]
	return out


## One page drawn into a texture: the page image, its title, and its rows of couplets.
func _draw_page(book_dir: String, layout: Dictionary, page: Dictionary, font: Font) -> Texture2D:
	var info: Dictionary = layout[page["kind"]]
	var image := Image.load_from_file(book_dir + String(info["image"]).get_file())
	var vp := SubViewport.new()
	vp.size = image.get_size()
	vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	add_child(vp)
	var bg := TextureRect.new()
	bg.texture = ImageTexture.create_from_image(image)
	vp.add_child(bg)
	var px := Vector2(vp.size)
	var boxes: Array = info["boxes"]
	var cells := {}  # (line, side) -> box in pixels
	for b in boxes:
		var r: Array = b["box"]
		cells[[b["role"], int(b["line"]), b["side"]]] = Rect2(r[0] * px.x, r[1] * px.y, (r[2] - r[0]) * px.x, (r[3] - r[1]) * px.y)
	# One size for all the page's hemistichs: the largest at which every one fits its cell.
	var size := 64
	for i in range(page["rows"].size()):
		var row: Dictionary = page["rows"][i]
		if not row.has("couplet"):
			continue
		for j in 2:
			var cell: Rect2 = cells[["hemistich", i + 1, "right" if j == 0 else "left"]]
			size = mini(size, _fit(font, row["couplet"][j], cell))
	for i in range(page["rows"].size()):
		var row: Dictionary = page["rows"][i]
		if row.has("heading"):
			_label(vp, font, row["heading"], cells[["hemistich", i + 1, "right"]], size, RUBRIC)
		else:
			_label(vp, font, row["couplet"][0], cells[["hemistich", i + 1, "right"]], size, INK)
			_label(vp, font, row["couplet"][1], cells[["hemistich", i + 1, "left"]], size, INK)
	if page["title"] != "" and cells.has(["title", 0, "centre"]):
		var cell: Rect2 = cells[["title", 0, "centre"]]
		_label(vp, font, page["title"], cell, _fit(font, page["title"], cell), INK)
	await RenderingServer.frame_post_draw
	var drawn := vp.get_texture().get_image()
	vp.queue_free()
	drawn.generate_mipmaps()
	return ImageTexture.create_from_image(drawn)


## The largest font size at which `text` fits `cell` (width, and nasta'liq's tall line).
func _fit(font: Font, text: String, cell: Rect2) -> int:
	var s := 64
	while s > 8:
		var w := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, s).x
		if w <= cell.size.x * 0.97 and font.get_height(s) <= cell.size.y * 1.35:
			return s
		s -= 1
	return s


func _label(vp: SubViewport, font: Font, text: String, cell: Rect2, size: int, colour: Color) -> void:
	var label := Label.new()
	label.text = text
	label.text_direction = Control.TEXT_DIRECTION_RTL
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.position = cell.position
	label.size = cell.size
	label.add_theme_font_override("font", font)
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", colour)
	vp.add_child(label)


func _page_material(lamp: Dictionary, leaf: bool) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://book_page.gdshader")
	for k in lamp:
		m.set_shader_parameter(k, lamp[k])
	m.set_shader_parameter("turning", leaf)
	m.set_shader_parameter("page_width", _size.x)
	materials.append(m)
	return m


func _plain(colour: Color, lamp: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://lamp_light.gdshader")
	for k in lamp:
		m.set_shader_parameter(k, lamp[k])
	m.set_shader_parameter("albedo_color", colour)
	materials.append(m)
	return m


func _wood() -> ShaderMaterial:
	return _plain(Color(0.36, 0.22, 0.12), _lamp)
