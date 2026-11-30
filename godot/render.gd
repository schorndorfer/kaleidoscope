# Render a view of a core-exported space in Godot, for the Godot spike (pl-s35.1).
#
#   Godot --path godot --script render.gd -- --glb <space.glb> --layout <layout.json> \
#       --view glass --hour 8 --day 172 --out /tmp/godot.png [--frames 120] [--sdfgi] [--linear]
#
# The glTF is loaded at runtime (no editor import), so the core's file is used as is; its
# axes are Godot's (y up, metres). The sun comes from the same low-precision formula as the
# viewer and Blender. Stained glass becomes a translucent material: whether Godot colours the
# sunlight through it is the first question.
extends SceneTree

const SHIRAZ_LATITUDE := 29.6
const SKY_COLOR := Color(0.45, 0.62, 1.0)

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
	var toward_sun := sun_direction(float(args.get("hour", "8")), int(args.get("day", "172")))
	var scene := load_space(args["glb"])
	if not args.has("native"):
		light_through_glass(scene, layout, toward_sun)
	root.add_child(scene)
	var view: Dictionary = {}
	for v in layout["views"]:
		if v["id"] == args.get("view", "glass"):
			view = v
	var toward := toward_sun

	var sun := DirectionalLight3D.new()
	sun.light_energy = 5.0 / PI  # a 5 W/m² sun on a white surface, as Cycles' pixels read it
	sun.light_color = Color(1.0, 0.93, 0.85)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 80.0
	root.add_child(sun)
	sun.look_at_from_position(Vector3.ZERO, -toward, Vector3.UP if absf(toward.y) < 0.99 else Vector3.FORWARD)

	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = SKY_COLOR * 0.8
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = SKY_COLOR
	env.ambient_light_energy = 0.8 if args.has("sdfgi") else 0.0
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.tonemap_exposure = pow(2.0, float(args.get("exposure", "0")))
	if args.has("sdfgi"):
		env.sdfgi_enabled = true
		env.sdfgi_use_occlusion = true
	var world := WorldEnvironment.new()
	world.environment = env
	root.add_child(world)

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


func load_space(path: String) -> Node3D:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(path, state)
	assert(err == OK, "could not read %s" % path)
	var scene := doc.generate_scene(state) as Node3D
	var glass := 0
	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		var m := mesh as MeshInstance3D
		for s in range(m.mesh.get_surface_count()):
			var mat := m.mesh.surface_get_material(s) as StandardMaterial3D
			if mat and mat.resource_name.begins_with("glass-"):
				# Stained glass: translucent, coloured by its texture, clear outside the windows.
				var g := mat.duplicate() as StandardMaterial3D
				g.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				g.cull_mode = BaseMaterial3D.CULL_DISABLED
				g.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
				m.set_surface_override_material(s, g)
				glass += 1
	print("PL loaded ", path, " glass surfaces ", glass)
	return scene


# Give every opaque surface the space shader (space.gdshader), with the glass it's lit
# through: the layout's windows and skylights as flat panes, and the dome's drum.
func light_through_glass(scene: Node3D, layout: Dictionary, toward_sun: Vector3) -> void:
	var assets_dir: String = args["glb"].get_base_dir().get_base_dir().get_base_dir() + "/"
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets_dir + "manifest.json"))
	var paths := {}
	for a in manifest["assets"]:
		paths[a["id"]] = assets_dir + a["path"]
	var panes := []
	for room in layout["rooms"]:
		for wall in room["walls"]:
			for o in wall["openings"]:
				if o["kind"] == "window" and o.has("glass") and o.has("panel"):
					panes.append({"plane": wall["plane"], "panel": o["panel"], "glass": o["glass"][0]})
		if room.has("skylight"):
			var sk: Dictionary = room["skylight"]
			panes.append({"plane": sk["plane"], "panel": sk["panel"], "glass": sk["glass"][0]})
	var shader := load("res://space.gdshader") as Shader
	var params := {"sun_dir": toward_sun, "pane_count": mini(panes.size(), 4)}
	# The open sky's radiance (the background's colour: a uniform sky), times daylight.
	var daylight := smoothstep(-6.0, 20.0, rad_to_deg(asin(toward_sun.y)))
	params["sky_radiance"] = Vector3(SKY_COLOR.r, SKY_COLOR.g, SKY_COLOR.b) * 0.8 * daylight
	var origins := []; var us := []; var vs := []; var ns := []; var rects := []
	for i in range(mini(panes.size(), 4)):
		var p: Dictionary = panes[i]
		var pl: Dictionary = p["plane"]
		origins.append(_v3(pl["origin"])); us.append(_v3(pl["u"])); vs.append(_v3(pl["v"])); ns.append(_v3(pl["normal"]))
		var r: Dictionary = p["panel"]
		rects.append(Vector4(r["x0"], r["x1"], r["y0"], r["y1"]))
		params["pane_glass_%d" % i] = _texture(paths[p["glass"]])
	params["pane_origin"] = origins; params["pane_u"] = us; params["pane_v"] = vs
	params["pane_n"] = ns; params["pane_rect"] = rects
	for room in layout["rooms"]:
		if room.has("dome"):
			var d: Dictionary = room["dome"]
			params["has_drum"] = true
			params["drum"] = Vector4(d["center"][0], d["center"][1], d["radius"], d["drum"]["y0"])
			params["drum_top"] = d["drum"]["y1"]
			params["drum_glass"] = _texture(paths[d["glass"][0]])
	print("PL panes ", panes.size(), " drum ", params.get("has_drum", false))
	if args.has("bake"):
		params.merge(probe_params(assets_dir + "persia/bakes/" + args["bake"], layout, toward_sun))

	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		var m := mesh as MeshInstance3D
		for s in range(m.mesh.get_surface_count()):
			var mat := m.mesh.surface_get_material(s) as StandardMaterial3D
			if mat == null or mat.resource_name.begins_with("glass-"):
				continue
			var sm := ShaderMaterial.new()
			sm.shader = shader
			sm.set_shader_parameter("albedo_color", mat.albedo_color)
			sm.set_shader_parameter("use_texture", mat.albedo_texture != null)
			if mat.albedo_texture:
				sm.set_shader_parameter("albedo_texture", mat.albedo_texture)
			sm.set_shader_parameter("use_vertex_color", mat.vertex_color_use_as_albedo)
			for k in params:
				sm.set_shader_parameter(k, params[k])
			m.set_surface_override_material(s, sm)


# The probes baked in Blender (blender/bake_bounce.py), blended for the sun as the web viewer
# blends them (web/src/bakedLight.ts): each moment weighted by how near its sun is, (1 −
# angle/30°)², times the sun's strength, plus the sky's bake. One 3D atlas per direction.
func probe_params(manifest_path: String, layout: Dictionary, toward_sun: Vector3) -> Dictionary:
	var meta: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(manifest_path + ".json"))
	var dir := manifest_path.get_base_dir() + "/"
	var elev := rad_to_deg(asin(toward_sun.y))
	var strength := smoothstep(0.0, 8.0, elev)
	var daylight := smoothstep(-6.0, 20.0, elev)
	var weights := []
	var total := 0.0
	for b in meta["bakes"]:
		var s := Vector3(b["toward_sun"][0], b["toward_sun"][1], b["toward_sun"][2])
		var w := pow(maxf(0.0, 1.0 - acos(clampf(s.dot(toward_sun), -1.0, 1.0)) / deg_to_rad(30.0)), 2.0)
		weights.append(w)
		total += w
	var sources := []  # [weight, file]
	for i in range(weights.size()):
		if weights[i] > 0.0:
			sources.append([weights[i] / total * strength, meta["bakes"][i]["file"]])
	sources.append([daylight, meta["sky"]])

	var count := 0
	for r in meta["rooms"]:
		count += int(r["size"][0]) * int(r["size"][1]) * int(r["size"][2])
	var blended := PackedFloat32Array()
	blended.resize(count * 18)
	for src in sources:
		var bytes := FileAccess.get_file_as_bytes(dir + src[1])
		for k in range(count * 18):
			blended[k] += src[0] * bytes.decode_half(k * 2)

	var atlas: Array = meta["atlas"]  # X, Y, Z
	var X := int(atlas[0]); var Y := int(atlas[1]); var Z := int(atlas[2])
	var textures := []
	var start := 0
	var grids := []
	for d in range(6):
		grids.append(PackedFloat32Array())
		grids[d].resize(X * Y * Z * 3)
	for r in meta["rooms"]:
		var nx := int(r["size"][0]); var ny := int(r["size"][1]); var nz := int(r["size"][2])
		var ox := int(r["offset"][0]); var oy := int(r["offset"][1]); var oz := int(r["offset"][2])
		for d in range(6):
			var k := (start * 6 + d * nx * ny * nz) * 3
			for z in range(nz):
				for y in range(ny):
					for x in range(nx):
						var o := (((oz + z) * Y + oy + y) * X + ox + x) * 3
						grids[d][o] = blended[k]; grids[d][o + 1] = blended[k + 1]; grids[d][o + 2] = blended[k + 2]
						k += 3
		start += nx * ny * nz
	for d in range(6):
		var layers: Array[Image] = []
		for z in range(Z):
			var slice: PackedFloat32Array = grids[d].slice(z * X * Y * 3, (z + 1) * X * Y * 3)
			layers.append(Image.create_from_data(X, Y, false, Image.FORMAT_RGBF, slice.to_byte_array()))
		var tex := ImageTexture3D.new()
		tex.create(Image.FORMAT_RGBF, X, Y, Z, false, layers)
		textures.append(tex)

	var out := {
		"has_probes": true,
		# The bake holds E/π (Cycles' diffuse "light": what multiplies albedo), and Godot's
		# sun here gives radiance albedo·E/π too, so the probes go in as they are.
		"probe_scale": 1.0,
		"probe_spacing": meta["spacing"],
		"probe_atlas": Vector3(X, Y, Z),
		"room_count": meta["rooms"].size(),
	}
	var names := ["probe_px", "probe_nx", "probe_py", "probe_ny", "probe_pz", "probe_nz"]
	for d in range(6):
		out[names[d]] = textures[d]
	var zones := []; var heights := []; var origins := []; var sizes := []; var offsets := []
	for r in meta["rooms"]:
		var room: Dictionary = {}
		for lr in layout["rooms"]:
			if lr["id"] == r["id"]:
				room = lr
		var xs := []; var zs := []
		for pt in room["floor"]:
			xs.append(pt[0]); zs.append(pt[1])
		zones.append(Vector4(xs.min(), xs.max(), zs.min(), zs.max()))
		var level := float(room.get("level", 0.0))
		heights.append(Vector2(level, level + float(room["height"]) + 0.5))
		origins.append(_v3(r["origin"])); sizes.append(_v3(r["size"])); offsets.append(_v3(r["offset"]))
	out["room_zone"] = zones; out["room_height"] = heights; out["room_origin"] = origins
	out["room_size"] = sizes; out["room_offset"] = offsets
	print("PL probes ", count, " atlas ", atlas, " sources ", sources.size())
	return out


func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _texture(path: String) -> Texture2D:
	var image := Image.load_from_file(path)
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)


func sun_direction(hour: float, day: int) -> Vector3:
	var deg := PI / 180.0
	var decl := -23.44 * deg * cos(2.0 * PI / 365.0 * (day + 10))
	var ha := 15.0 * deg * (hour - 12.0)
	var lat := SHIRAZ_LATITUDE * deg
	var sin_elev := sin(lat) * sin(decl) + cos(lat) * cos(decl) * cos(ha)
	var elev := asin(sin_elev)
	var az := PI + atan2(sin(ha), cos(ha) * sin(lat) - tan(decl) * cos(lat))
	return Vector3(cos(elev) * sin(az), sin_elev, cos(elev) * cos(az))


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
