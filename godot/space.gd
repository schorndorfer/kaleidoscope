# Building a core-exported space in Godot: the glTF loaded at runtime (no editor import:
# its axes are Godot's, y up, metres), every opaque surface lit through the stained glass
# (space.gdshader), the probes baked in Blender, and the sun and sky. Shared by render.gd
# (still images) and world.gd (the walkable scene); load it with preload("res://space.gd").
extends RefCounted

const SHIRAZ_LATITUDE := 29.6
const SKY_COLOR := Color(0.45, 0.62, 1.0)


# The sun, a uniform sky and a fixed, untoned exposure (2^exposure), added under `parent`.
# Returns the sun, so it can be turned as the hour changes.
static func add_sky(parent: Node, toward_sun: Vector3, exposure: float = 0.0) -> DirectionalLight3D:
	var sun := DirectionalLight3D.new()
	sun.light_energy = 5.0 / PI  # a 5 W/m² sun on a white surface, as Cycles' pixels read it
	sun.light_color = Color(1.0, 0.93, 0.85)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 80.0
	parent.add_child(sun)
	point_sun(sun, toward_sun)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = SKY_COLOR * 0.8
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_energy = 0.0  # indirect light is the probes' (space.gdshader)
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.tonemap_exposure = pow(2.0, exposure)
	var world := WorldEnvironment.new()
	world.environment = env
	parent.add_child(world)
	return sun


static func point_sun(sun: DirectionalLight3D, toward_sun: Vector3) -> void:
	var up := Vector3.UP if absf(toward_sun.y) < 0.99 else Vector3.FORWARD
	sun.look_at_from_position(Vector3.ZERO, -toward_sun, up)


static func load_space(path: String) -> Node3D:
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
# through: the layout's windows and skylights as flat panes, and the dome's drum; and the
# probes baked as `bake` (a manifest in persia/bakes/), if given. Returns the materials, so
# their sun can be moved later.
static func light_through_glass(
	scene: Node3D, layout: Dictionary, toward_sun: Vector3, assets_dir: String, bake: String = ""
) -> Array[ShaderMaterial]:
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
	if bake != "":
		params.merge(probe_params(assets_dir + "persia/bakes/" + bake, layout, toward_sun))
	var materials: Array[ShaderMaterial] = []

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
			materials.append(sm)
	return materials


# The probes baked in Blender (blender/bake_bounce.py), blended for the sun as the web viewer
# blends them (web/src/bakedLight.ts): each moment weighted by how near its sun is, (1 −
# angle/30°)², times the sun's strength, plus the sky's bake. One 3D atlas per direction.
static func probe_params(manifest_path: String, layout: Dictionary, toward_sun: Vector3) -> Dictionary:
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


static func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


static func _texture(path: String) -> Texture2D:
	var image := Image.load_from_file(path)
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)


static func sun_direction(hour: float, day: int) -> Vector3:
	var deg := PI / 180.0
	var decl := -23.44 * deg * cos(2.0 * PI / 365.0 * (day + 10))
	var ha := 15.0 * deg * (hour - 12.0)
	var lat := SHIRAZ_LATITUDE * deg
	var sin_elev := sin(lat) * sin(decl) + cos(lat) * cos(decl) * cos(ha)
	var elev := asin(sin_elev)
	var az := PI + atan2(sin(ha), cos(ha) * sin(lat) - tan(decl) * cos(lat))
	return Vector3(cos(elev) * sin(az), sin_elev, cos(elev) * cos(az))
