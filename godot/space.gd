# Building a core-exported space in Godot: the glTF loaded at runtime (no editor import:
# its axes are Godot's, y up, metres), every opaque surface lit through the stained glass
# (space.gdshader), the probes baked in Blender, and the sun and sky. Shared by render.gd
# (still images) and world.gd (the walkable scene); load it with preload("res://space.gd").
extends RefCounted

const Worlds := preload("res://worlds.gd")
const SKY_COLOR := Color(0.45, 0.62, 1.0)
# The light-shaft haze's density (per metre) when set (>= 0): render.gd's --fog, so stills can
# be compared with Cycles, which renders without haze. Below 0: the shader's own (0.03).
static var fog_density := -1.0
const WATER_ROUGHNESS := 0.03  # still water: nearly a mirror
const POLISHED_ROUGHNESS := 0.12  # a polished stone floor: soft reflections
const GLAZE_ROUGHNESS := 0.4  # glazed tile (pl-51j.4): a soft sheen, the room in it at grazing
const GLAZE_GLINT := 0.35  # how bright the sun's glint on a glaze is
const CARPET_SHEEN := 0.2  # how much lighter a carpet is seen with its pile (pl-7bw), as the web's


# The sun, a uniform sky and a fixed, untoned exposure (2^exposure), added under `parent`.
# Returns the sun, so it can be turned as the hour changes.
# The open sky's material (day_sky.gdshader), shared by the water's mirrors (their
# Environment copies share its Sky), turned by set_sun.
static var sky_material: ShaderMaterial
# The stained glass (glass.gdshader), which glows from outside at night (pl-98q).
static var glass_materials: Array[ShaderMaterial] = []


static func add_sky(parent: Node, toward_sun: Vector3, exposure: float = 0.0) -> DirectionalLight3D:
	var sun := DirectionalLight3D.new()
	sun.light_energy = 5.0 / PI  # a 5 W/m² sun on a white surface, as Cycles' pixels read it
	sun.light_color = Color(1.0, 0.93, 0.85)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 80.0
	# Less bias than Godot's (0.1, 2.0): where a wall meets a vault or a ceiling, the sun's light
	# crept that far past the junction, bright lines along the arches (pl-s35.10). No acne
	# at these on the court's paving or the hall's carpets.
	sun.shadow_bias = 0.02
	sun.shadow_normal_bias = 0.5
	parent.add_child(sun)
	point_sun(sun, toward_sun)
	var env := Environment.new()
	# The sky (a Sky resource, not a flat background colour: with volumetric fog on, a flat
	# colour came out squared, the sky far too dark): day_sky.gdshader, whose zenith is the
	# uniform sky the light model and Cycles use (SKY_COLOR * 0.8 * daylight, linear), brighter
	# toward the horizon, with the sun's disc (pl-2rl.2). set_sun keeps it with the sun.
	sky_material = ShaderMaterial.new()
	sky_material.shader = load("res://day_sky.gdshader")
	sky_material.set_shader_parameter("sun_dir", toward_sun)
	sky_material.set_shader_parameter("sky_radiance", sky_radiance(toward_sun))
	var sky := Sky.new()
	sky.sky_material = sky_material
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_energy = 0.0  # indirect light is the probes' (space.gdshader)
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.tonemap_exposure = pow(2.0, exposure)
	# Reflections of what's on screen, in the water and the polished floors (their materials
	# are glossy: light_through_glass).
	env.ssr_enabled = true
	env.ssr_max_steps = 96
	env.ssr_fade_in = 0.1
	env.ssr_fade_out = 2.0
	# Light shafts: Godot's volumetric fog lights the air with the sun; only the roofed rooms
	# hold any (their FogVolumes: light_through_glass), so the open court stays clear.
	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.0
	env.volumetric_fog_length = 25.0  # a room's depth: finer slices where the beams are
	env.volumetric_fog_detail_spread = 2.0
	env.volumetric_fog_sky_affect = 0.0  # no blue veil: only the sun lights the air
	env.volumetric_fog_anisotropy = 0.6  # dust scatters forward: beams glow toward the light
	var world := WorldEnvironment.new()
	world.environment = env
	parent.add_child(world)
	return sun


static func point_sun(sun: DirectionalLight3D, toward_sun: Vector3) -> void:
	var up := Vector3.UP if absf(toward_sun.y) < 0.99 else Vector3.FORWARD
	sun.look_at_from_position(Vector3.ZERO, -toward_sun, up)
	# The sun's strength ramps from 0 at the horizon to full at 8° up, as the web viewer's.
	# Left on below it, it shone up through the floors (sheets without thickness) and lit the
	# rooms at night, leaking along every wall's and column's foot.
	var elev := rad_to_deg(asin(clampf(toward_sun.y, -1.0, 1.0)))
	sun.light_energy = 5.0 / PI * smoothstep(0.0, 8.0, elev)
	sun.visible = elev > 0.0
	for g in glass_materials:
		if g.shader == preload("res://orosi_glass.gdshader"):
			g.set_shader_parameter("daylight", smoothstep(0.0, 20.0, elev))


static func load_space(path: String) -> Node3D:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(path, state)
	assert(err == OK, "could not read %s" % path)
	var scene := doc.generate_scene(state) as Node3D
	var glass := 0
	glass_materials.clear()
	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		var m := mesh as MeshInstance3D
		for s in range(m.mesh.get_surface_count()):
			var mat := m.mesh.surface_get_material(s) as StandardMaterial3D
			if mat and mat.resource_name.begins_with("glass-"):
				# Stained glass, lit by what's behind it (glass.gdshader); it casts no shadow
				# (the sun through it is coloured by space.gdshader instead).
				var g := ShaderMaterial.new()
				if String(m.name).begins_with("hall-east-glass"):
					g.shader = preload("res://orosi_glass.gdshader")
				else:
					g.shader = load("res://glass.gdshader")
				g.set_shader_parameter("glass", mat.albedo_texture)
				glass_materials.append(g)
				m.set_surface_override_material(s, g)
				m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				glass += 1
	print("PL loaded ", path, " glass surfaces ", glass)
	return scene


# Whether the wind moves any of a surface: its vertex colours' alpha, below one (the core's
# with_sway).
static func _sways(mesh: Mesh, surface: int) -> bool:
	var colours: PackedColorArray = mesh.surface_get_arrays(surface)[Mesh.ARRAY_COLOR]
	for c in colours:
		if c.a < 0.996:
			return true
	return false


# Give every opaque surface the space shader (space.gdshader), with the glass it's lit
# through: the layout's windows and skylights as flat panes, and the dome's drum; and the
# probes baked as `bake` (a manifest in the world's bakes/), if given. Returns the materials and
# the bakes ({materials, bakes}), for set_sun.
static func light_through_glass(
	scene: Node3D, layout: Dictionary, toward_sun: Vector3, assets_dir: String, world_id: String, bake: String = ""
) -> Dictionary:
	var paths := {}
	var recesses := {}  # wall textures whose arches are set back, by asset id (pl-psu.20)
	for a in Worlds.entries(assets_dir, world_id):
		paths[a["id"]] = assets_dir + a["path"]
		if a.has("recess"):
			recesses[a["id"]] = a["recess"].merged({"period": a["params"]["period"]})
	var panes := []
	var orosi_pane := -1
	for room in layout["rooms"]:
		for wall in room["walls"]:
			for o in wall["openings"]:
				if o["kind"] == "window" and o.has("glass") and o.has("panel"):
					if o["id"] == "hall-east-glass":
						orosi_pane = panes.size()
					panes.append({"plane": wall["plane"], "panel": o["panel"], "glass": o["glass"][0]})
		if room.has("skylight"):
			var sk: Dictionary = room["skylight"]
			panes.append({"plane": sk["plane"], "panel": sk["panel"], "glass": sk["glass"][0]})
	var shader := load("res://space.gdshader") as Shader
	# Double-sided glTF materials (the importer turns culling off for them) keep both sides.
	var two_sided := load("res://space_two_sided.gdshader") as Shader
	var params := {"sun_dir": toward_sun, "pane_count": mini(panes.size(), 4)}
	params["orosi_pane"] = orosi_pane
	params["sky_radiance"] = sky_radiance(toward_sun)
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
		# A dome whose drum has windows (the hammam's cold hall is lit by an eye at its
		# crown instead: a skylight pane).
		if room.has("dome") and not room["dome"]["glass"].is_empty():
			var d: Dictionary = room["dome"]
			params["has_drum"] = true
			params["drum"] = Vector4(d["center"][0], d["center"][1], d["radius"], d["drum"]["y0"])
			params["drum_top"] = d["drum"]["y1"]
			params["drum_glass"] = _texture(paths[d["glass"][0]])
	print("PL panes ", panes.size(), " drum ", params.get("has_drum", false))
	var bakes := {}
	if bake != "":
		bakes = load_bakes(assets_dir + world_id + "/bakes/" + bake, layout)
		params.merge(bakes["params"])
		params.merge(probe_weights(bakes, toward_sun))
	var materials: Array[ShaderMaterial] = []
	var polished := {}  # the floors of rooms with polished floors, by mesh name
	for room in layout["rooms"]:
		if room.get("polished_floor", false):
			polished["%s/floor" % room["id"]] = true

	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		var m := mesh as MeshInstance3D
		# Shadows from both sides of every face: a vault's faces point down into its room,
		# away from a high sun, and culled from the shadow map they'd let the sun through the
		# roof.
		if m.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:  # glass casts none
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED
		for s in range(m.mesh.get_surface_count()):
			var mat := m.mesh.surface_get_material(s) as StandardMaterial3D
			if mat == null or mat.resource_name.begins_with("glass-"):
				continue
			var sm := ShaderMaterial.new()
			sm.set_shader_parameter("albedo_color", mat.albedo_color)
			sm.set_shader_parameter("use_texture", mat.albedo_texture != null)
			if mat.albedo_texture:
				sm.set_shader_parameter("albedo_texture", mat.albedo_texture)
			# A surface with vertex colours is coloured by them (the columns, the muqarnas): glTF has
			# no flag saying so, so Godot's importer leaves vertex_color_use_as_albedo off, and the
			# surfaces came out white.
			var has_colours: bool = (m.mesh.surface_get_format(s) & Mesh.ARRAY_FORMAT_COLOR) != 0
			sm.set_shader_parameter("use_vertex_color", mat.vertex_color_use_as_albedo or has_colours)
			var both_sides := mat.cull_mode == BaseMaterial3D.CULL_DISABLED
			if has_colours and _sways(m.mesh, s):
				sm.shader = load("res://space_two_sided_swaying.gdshader" if both_sides else "res://space_swaying.gdshader")
			else:
				sm.shader = two_sided if both_sides else shader
			sm.set_shader_parameter(
				"alpha_cut", mat.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			)
			# A wall texture whose arches are set back (the court's arcades): lit in depth.
			var recess: Dictionary = recesses.get(String(mat.resource_name), {})
			if not recess.is_empty():
				sm.set_shader_parameter("recess_on", true)
				sm.set_shader_parameter("recess_mask", _texture(assets_dir + recess["mask"]))
				sm.set_shader_parameter("recess_albedo", _texture(assets_dir + recess["albedo"]))
				sm.set_shader_parameter("recess_depth", float(recess["depth"]))
				sm.set_shader_parameter("recess_period", Vector2(recess["period"][0], recess["period"][1]))
			if String(mat.resource_name).begins_with("carpet-"):
				sm.set_shader_parameter("pile_sheen", CARPET_SHEEN)  # the pile leans along +z
			if mat.resource_name == "water":
				sm.set_shader_parameter("roughness", WATER_ROUGHNESS)
				sm.set_shader_parameter("is_water", true)
				_set_pool(sm, m, layout, paths.get("pool-tiles", ""))
			elif polished.has(String(m.name)) or polished.has(String(m.get_parent().name)):
				sm.set_shader_parameter("roughness", POLISHED_ROUGHNESS)
			elif mat.albedo_texture and absf(mat.roughness - 0.6) < 0.01:
				# Glazed tile: the core marks a textured part's glaze by its roughness (gltf.py
				# GLAZED_ROUGHNESS; brick and plaster are rougher).
				sm.set_shader_parameter("roughness", GLAZE_ROUGHNESS)
				sm.set_shader_parameter("glaze", GLAZE_GLINT)
			for k in params:
				sm.set_shader_parameter(k, params[k])
			m.set_surface_override_material(s, sm)
			materials.append(sm)
	# The air of each roofed room, for the light shafts, tinted like the surfaces.
	var shafts := load("res://light_shafts.gdshader") as Shader
	for room in layout["rooms"]:
		if room.has("sky"):
			continue  # open to the sky: no haze
		var xs := []; var zs := []
		for pt in room["floor"]:
			xs.append(pt[0]); zs.append(pt[1])
		var level := float(room.get("level", 0.0))
		var fog := FogVolume.new()
		fog.size = Vector3(xs.max() - xs.min(), float(room["height"]), zs.max() - zs.min())
		fog.position = Vector3((xs.max() + xs.min()) / 2.0, level + float(room["height"]) / 2.0, (zs.max() + zs.min()) / 2.0)
		var fm := ShaderMaterial.new()
		fm.shader = shafts
		for k in params:
			fm.set_shader_parameter(k, params[k])
		if fog_density >= 0.0:
			fm.set_shader_parameter("density", fog_density)
		fm.set_shader_parameter("beams", float(room.get("haze", 1.0)))
		fog.material = fm
		scene.add_child(fog)
		materials.append(fm)
	_add_wall_bands(scene, layout)
	_thicken_roofs(scene, layout)
	return {"materials": materials, "bakes": bakes}


# The walls are sheets, and a roof meets them at their inner face with nothing beyond: below
# ground (the hammam) there's no earth over the rooms, so the sun, nearly overhead, came in at
# the junctions of the walls' tops with the vaults and domes and drew a bright line along every
# wall's foot (pl-s35.10). Such walls are thick, earth behind them: give each a band of it
# behind its top, above its openings, that only casts shadows. (0.3 m left part of the line,
# 0.5 m a trace, 0.8 m none.) Rooms above ground have none: there it would shade windows.
const WALL_BAND := 1.0  # metres behind the wall, and above its top

# Where a wall's top meets its roof exactly (the hot hall's arches, the stair's ceiling), a
# point on the wall's last row lies on its own shadow caster, and no bias shadows it: a
# hairline of sun (pl-53m). Give each roof a twin a few centimetres above it that only casts
# shadows, so what's at the roof's edge sees a caster above it. Thin, as it narrows the light
# through the eyes in the vaults by its height × tan of the sun's zenith angle: at 2.5 cm the
# hot hall's floor keeps 95% of its sun at 9:00 in June (5 cm kept 91%), and the lines go.
const ROOF_TWIN := 0.025
static func _thicken_roofs(scene: Node3D, layout: Dictionary) -> void:
	for m in Worlds.roofs(scene, layout):
		var twin := MeshInstance3D.new()
		twin.mesh = m.mesh
		twin.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		twin.transform = m.transform.translated(Vector3(0, ROOF_TWIN, 0))
		m.get_parent().add_child(twin)
static func _add_wall_bands(scene: Node3D, layout: Dictionary) -> void:
	var above := {}  # rooms at ground level, on the plan: no earth there
	var floors := {}  # every room's, for the earth behind a wall to stop short of the next room
	for room in layout["rooms"]:
		var f := PackedVector2Array(room["floor"].map(func(q: Array) -> Vector2: return Vector2(q[0], q[1])))
		floors[room["id"]] = f
		if float(room.get("level", 0.0)) >= 0.0:
			above[room["id"]] = f
	for room in layout["rooms"]:
		if room["ceiling"] in ["dome", "flat", "vaults"] and float(room.get("level", 0.0)) >= 0.0:
			_thicken_walls(scene, room)
		# A shell room below ground is a door through a wall (the baths' passages): the rooms
		# either side have the earth.
		if float(room.get("level", 0.0)) >= 0.0 or room["ceiling"] == "shell":
			continue
		if room["ceiling"] == "flat":
			_add_lid(scene, room)  # the bent passage: sun crept along its ceiling's edges, as the vestibule's
		for wall in room["walls"]:
			# The stair's top wall is the vestibule's too: its earth would stand in that room.
			if wall["openings"].any(func(o: Dictionary) -> bool: return above.has(o.get("to"))):
				continue
			var top := 0.0
			for q in wall["outline"]:
				top = maxf(top, float(q[1]))
			var bottom := 0.0  # earth all the way down, but over the doors (a stair's wall tops slope)
			for o in wall["openings"]:
				if o["kind"] == "niche":
					continue
				for outline in o["outlines"]:
					for q in outline:
						bottom = maxf(bottom, float(q[1]))
			var pl: Dictionary = wall["plane"]
			var u := _v3(pl["u"]); var v := _v3(pl["v"]); var n := _v3(pl["normal"])
			var length := float(wall["length"])
			# As deep as the earth goes before the next room (the baths' walls are 0.6 m, pl-se8).
			var in_another := func(at: Vector3) -> bool:
				var p2 := Vector2(at.x, at.z)
				return floors.keys().any(func(k: String) -> bool: return k != room["id"] and Geometry2D.is_point_in_polygon(p2, floors[k]))
			var deep := WALL_BAND
			for along in [-0.45, 0.0, 0.45]:
				for d in range(1, 21):
					if in_another.call(_v3(pl["origin"]) + u * along * length - n * (WALL_BAND * d / 20.0)):
						deep = minf(deep, WALL_BAND * (d - 1) / 20.0)
						break
			if deep <= 0.0:
				continue
			# Past each end, round the corner, as far as the earth goes before another room.
			var ends := [-length / 2.0, length / 2.0]
			for side: int in [-1, 1]:
				var reach := 0.0
				for d in range(1, 21):
					var past: Vector3 = _v3(pl["origin"]) + u * side * (length / 2.0 + WALL_BAND * d / 20.0)
					if in_another.call(past - n * 0.02) or in_another.call(past - n * deep):
						break
					reach = WALL_BAND * d / 20.0
				ends[(side + 1) / 2] += side * reach
			var box := BoxMesh.new()
			box.size = Vector3(ends[1] - ends[0], top + WALL_BAND - bottom, deep)
			var band := MeshInstance3D.new()
			band.mesh = box
			band.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
			band.transform = Transform3D(Basis(u, v, n), _v3(pl["origin"])  # the outline is centred on it
				+ u * ((ends[0] + ends[1]) / 2.0) + v * ((bottom + top + WALL_BAND) / 2.0) - n * (deep / 2.0))
			scene.add_child(band)


# The dome chamber and the vestibule, above ground, leaked the same way, along their corners and
# their walls' feet (pl-g4d). Their walls get their thickness too, but a dome's only up to the
# drum's foot (the windows are just above), and round the door, a little clear of the passage's
# lining. It must fit between the room and the court (nasir_al_mulk.py COURT_WALL), or it would
# shade the paving.
const THICK_WALL := 0.58  # metres
const DOOR_CLEAR := 0.05

static func _thicken_walls(scene: Node3D, room: Dictionary) -> void:
	if room["ceiling"] == "flat":
		_add_lid(scene, room)
	var foot := -0.3  # below the floor, for the line along the wall's foot
	var top := float(room["dome"]["drum"]["y0"]) if room.has("dome") else float(room["height"]) + 0.3
	for wall in room["walls"]:
		# Back only solid ends of vaulted rooms. The long walls contain
		# recessed glass and niches that must remain open to light.
		if room["ceiling"] == "vaults" and not wall["openings"].is_empty():
			continue
		var half := float(wall["length"]) / 2.0
		var parts := [Rect2(-half, foot, 2.0 * half, top - foot)]
		for o in wall["openings"]:
			var door := Rect2(o["outlines"][0][0][0], o["outlines"][0][0][1], 0.0, 0.0)
			for q in o["outlines"][0]:
				door = door.expand(Vector2(q[0], q[1]))
			door = door.grow(DOOR_CLEAR)
			parts = [
				Rect2(-half, foot, door.position.x + half, top - foot),
				Rect2(door.end.x, foot, half - door.end.x, top - foot),
				Rect2(door.position.x, foot, door.size.x, door.position.y - foot),
				Rect2(door.position.x, door.end.y, door.size.x, top - door.end.y),
			]
		var pl: Dictionary = wall["plane"]
		var u := _v3(pl["u"]); var v := _v3(pl["v"]); var n := _v3(pl["normal"])
		for r: Rect2 in parts:
			var box := BoxMesh.new()
			box.size = Vector3(r.size.x, r.size.y, THICK_WALL)
			var band := MeshInstance3D.new()
			band.mesh = box
			band.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
			var c := r.get_center()
			band.transform = Transform3D(Basis(u, v, n), _v3(pl["origin"]) + u * c.x + v * c.y - n * (THICK_WALL / 2.0 + 0.005))
			scene.add_child(band)


# A flat ceiling's thickness, out over the walls': the sun came in along its edges.
static func _add_lid(scene: Node3D, room: Dictionary) -> void:
	var first := Vector2(room["floor"][0][0], room["floor"][0][1])
	var plan := Rect2(first, Vector2.ZERO)
	for q in room["floor"]:
		plan = plan.expand(Vector2(q[0], q[1]))
	plan = plan.grow(THICK_WALL)
	var box := BoxMesh.new()
	box.size = Vector3(plan.size.x, 0.3, plan.size.y)
	var lid := MeshInstance3D.new()
	lid.mesh = box
	lid.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	var c := plan.get_center()
	lid.position = Vector3(c.x, float(room.get("level", 0.0)) + float(room["height"]) + 0.155, c.y)
	scene.add_child(lid)


# The probes baked in Blender (blender/bake_bounce.py): each bake (a moment, and the sky) as
# one 3D texture, the rooms' atlas with its six directions stacked in depth, built once.
# Returns the textures and the shader's fixed room parameters.
static func load_bakes(manifest_path: String, layout: Dictionary) -> Dictionary:
	var meta: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(manifest_path + ".json"))
	var dir := manifest_path.get_base_dir() + "/"
	var atlas: Array = meta["atlas"]  # X, Y, Z
	var X := int(atlas[0]); var Y := int(atlas[1]); var Z := int(atlas[2])
	var files := []
	for b in meta["bakes"]:
		files.append(b["file"])
	files.append(meta["sky"])
	var textures := []
	for f in files:
		var bytes := FileAccess.get_file_as_bytes(dir + f)
		var grid := PackedFloat32Array()
		grid.resize(X * Y * Z * 6 * 3)
		var k := 0
		for r in meta["rooms"]:
			var nx := int(r["size"][0]); var ny := int(r["size"][1]); var nz := int(r["size"][2])
			var ox := int(r["offset"][0]); var oy := int(r["offset"][1]); var oz := int(r["offset"][2])
			for d in range(6):  # a room's six grids, one after another, x fastest
				for z in range(nz):
					for y in range(ny):
						var o := (((d * Z + oz + z) * Y + oy + y) * X + ox) * 3
						for x in range(nx * 3):
							grid[o + x] = bytes.decode_half((k + x) * 2)
						k += nx * 3
		var layers: Array[Image] = []
		for z in range(Z * 6):
			var slice: PackedFloat32Array = grid.slice(z * X * Y * 3, (z + 1) * X * Y * 3)
			layers.append(Image.create_from_data(X, Y, false, Image.FORMAT_RGBF, slice.to_byte_array()))
		var tex := ImageTexture3D.new()
		tex.create(Image.FORMAT_RGBF, X, Y, Z * 6, false, layers)
		textures.append(tex)

	var params := {
		"has_probes": true,
		# The bake holds E/π (Cycles' diffuse "light": what multiplies albedo), and Godot's
		# sun here gives radiance albedo·E/π too, so the probes go in as they are.
		"probe_scale": 1.0,
		"probe_spacing": meta["spacing"],
		"probe_atlas": Vector3(X, Y, Z),
		"room_count": meta["rooms"].size(),
	}
	var zones := []; var heights := []; var origins := []; var sizes := []; var offsets := []
	for r in meta["rooms"]:
		var room: Dictionary = {}
		for lr in layout["rooms"]:
			if lr["id"] == r["id"]:
				room = lr
		var xs := []; var zs := []
		for pt in room["floor"]:
			xs.append(pt[0]); zs.append(pt[1])
		# The zone reaches through any wall holding a niche (the hall's muqarnas niche, the
		# iwan's hood), by its depth: set into the wall, it lies outside the floor, and was lit
		# as open sky (pl-r0l). Inside it, the probe lookup clamps to the room's nearest probes.
		var zone := Vector4(xs.min(), xs.max(), zs.min(), zs.max())
		for wall in room["walls"]:
			var n := _v3(wall["plane"]["normal"])  # into the room
			for o in wall["openings"]:
				if o["kind"] != "niche":
					continue
				var depth := float(o.get("depth", 0.0))
				if n.x > 0.5: zone.x -= depth
				elif n.x < -0.5: zone.y += depth
				elif n.z > 0.5: zone.z -= depth
				elif n.z < -0.5: zone.w += depth
		zones.append(zone)
		var level := float(room.get("level", 0.0))
		heights.append(Vector2(level, level + float(room["height"]) + 0.5))
		origins.append(_v3(r["origin"])); sizes.append(_v3(r["size"])); offsets.append(_v3(r["offset"]))
	params["room_zone"] = zones; params["room_height"] = heights; params["room_origin"] = origins
	params["room_size"] = sizes; params["room_offset"] = offsets
	print("PL bakes ", textures.size(), " atlas ", atlas)
	return {"meta": meta, "textures": textures, "params": params}


# Which bakes light the space for this sun, and how much, as the web viewer weighs them
# (web/src/bakedLight.ts): each moment by how near its sun is, (1 − angle/30°)², times the
# sun's strength (the three nearest), and the sky by daylight.
static func probe_weights(bakes: Dictionary, toward_sun: Vector3) -> Dictionary:
	var elev := rad_to_deg(asin(toward_sun.y))
	var strength := smoothstep(0.0, 8.0, elev)
	var daylight := smoothstep(-6.0, 20.0, elev)
	var scored := []
	var moments: Array = bakes["meta"]["bakes"]
	for i in range(moments.size()):
		var t: Array = moments[i]["toward_sun"]
		var angle := acos(clampf(Vector3(t[0], t[1], t[2]).dot(toward_sun), -1.0, 1.0))
		scored.append([pow(maxf(0.0, 1.0 - angle / deg_to_rad(30.0)), 2.0), i, angle])
	scored.sort_custom(func(a, b): return a[0] > b[0] or (a[0] == b[0] and a[2] < b[2]))
	var best := scored.slice(0, 3)
	var total := 0.0
	for s in best:
		total += s[0]
	if total == 0.0:  # further from every bake than the radius: the nearest alone
		best = [[1.0, scored[0][1], 0.0]]
		total = 1.0
	var textures: Array = bakes["textures"]
	var out := {"probe_3": textures[textures.size() - 1]}  # the sky
	var w := Vector4(0, 0, 0, daylight)
	for j in range(3):
		var pick: Array = best[j] if j < best.size() else best[0]
		out["probe_%d" % j] = textures[pick[1]]
		w[j] = pick[0] / total * strength if j < best.size() else 0.0
	out["probe_weight"] = w
	return out


# Turn the sun to `toward_sun` everywhere: the light, and every surface's sun, sky and bakes.
static func set_sun(
	sun: DirectionalLight3D, materials: Array, bakes: Dictionary, toward_sun: Vector3
) -> void:
	point_sun(sun, toward_sun)
	var params := {"sun_dir": toward_sun, "sky_radiance": sky_radiance(toward_sun)}
	if not bakes.is_empty():
		params.merge(probe_weights(bakes, toward_sun))
	for m in materials:
		for k in params:
			m.set_shader_parameter(k, params[k])
	if sky_material:
		sky_material.set_shader_parameter("sun_dir", toward_sun)
		sky_material.set_shader_parameter("sky_radiance", params["sky_radiance"])


# The open sky's radiance (the background's colour: a uniform sky), times daylight.
static func sky_radiance(toward_sun: Vector3) -> Vector3:
	var daylight := smoothstep(-6.0, 20.0, rad_to_deg(asin(toward_sun.y)))
	return Vector3(SKY_COLOR.r, SKY_COLOR.g, SKY_COLOR.b) * 0.8 * daylight


static func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


static func _texture(path: String) -> Texture2D:
	var image := Image.load_from_file(path)
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)


static func sun_direction(hour: float, day: int, latitude: float) -> Vector3:
	var deg := PI / 180.0
	var decl := -23.44 * deg * cos(2.0 * PI / 365.0 * (day + 10))
	var ha := 15.0 * deg * (hour - 12.0)
	var lat := latitude * deg
	var sin_elev := sin(lat) * sin(decl) + cos(lat) * cos(decl) * cos(ha)
	var elev := asin(sin_elev)
	var az := PI + atan2(sin(ha), cos(ha) * sin(lat) - tan(decl) * cos(lat))
	# The renderers' frame is right-handed with z south (core/frame.py, pl-5xc).
	return Vector3(cos(elev) * sin(az), sin_elev, -cos(elev) * cos(az))


# The pool under a water surface (pl-s92.5): its bounds, floor and tiles, for the shader to see
# into it. The pool is the layout's whose water holds the surface's middle.
static func _set_pool(sm: ShaderMaterial, m: MeshInstance3D, layout: Dictionary, tiles: String) -> void:
	# Before the scene is in the tree there's no global_transform: compose it from the parents.
	var xf := m.transform
	var n := m.get_parent()
	while n is Node3D:
		xf = (n as Node3D).transform * xf
		n = n.get_parent()
	var c := (xf * m.get_aabb()).get_center()
	for p in layout.get("pools", []):
		var w: float = p["width"] / 2.0
		var l: float = p["length"] / 2.0
		var x: float = p["center"][0]
		var z: float = p["center"][1]
		if absf(c.x - x) > w or absf(c.z - z) > l:
			continue
		var surface: float = float(p.get("base", 0.0)) + float(p["water_level"])
		sm.set_shader_parameter("has_pool", true)
		sm.set_shader_parameter("pool_box", Vector4(x - w, z - l, x + w, z + l))
		sm.set_shader_parameter("pool_floor", surface - float(p.get("depth", 0.6)))
		if tiles != "":
			sm.set_shader_parameter("pool_tiles", _texture(tiles))
		return
