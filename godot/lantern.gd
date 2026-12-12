# The drafting table's lamp (pl-0z9.10), as the web viewer's (web/src/lantern.ts): a hanging
# fānūs whose glass is the last design drawn at the table. A light with shadows burns at its
# flame; every surface's light() (space.gdshaderinc) colours it by the glass the ray to the flame
# crosses (lantern_light.gdshaderinc), the core's rule (persia/lantern.py glass_at), held to it
# point by point (tests/test_lantern.py through tools/godot_lantern.gd). Its place, size and
# first glass come from the core, in the `drafting-lantern` asset's params.
extends Node3D

const ASSET := "drafting-lantern"
const FLAME := Color(1.0, 0.62, 0.3)  # a candle, linear, as lamps.gd's oil flames
const ENERGY := 0.11  # one of the hall's oil lamps (lamps.gd); approved from pictures
const REACH := 9.0  # m
const GLOW := 0.35  # the panes' own glow, toward the eye: below the web's 0.6, as Godot's haze and glow lift it (owner, 12 Dec 2026)

var params: Dictionary = {}
var light: OmniLight3D
var materials: Array = []
var panes := StandardMaterial3D.new()
var glass: Texture2D


## `lit_materials`: the space's surfaces (Space.light_through_glass). False if the space has none.
func build(by_id: Dictionary, assets: String, scene: Node3D, lit_materials: Array) -> bool:
	if not by_id.has(ASSET) or not by_id.has(ASSET + "-glass"):
		return false
	params = by_id[ASSET]["params"]
	var f: Array = params["flame"]
	light = OmniLight3D.new()
	light.position = Vector3(f[0], f[1], f[2])
	light.light_color = FLAME.linear_to_srgb()
	light.light_energy = ENERGY
	light.omni_range = REACH
	light.omni_attenuation = 2.0
	light.light_specular = 0.0
	light.shadow_enabled = true
	light.shadow_bias = 0.03
	add_child(light)
	materials = lit_materials
	for m in materials:
		m.set_shader_parameter("lantern_on", 1.0)
		m.set_shader_parameter("lantern_flame", light.position)
		m.set_shader_parameter(
			"lantern_shape",
			Vector4(float(params["radius"]), float(params["glass"]), float(params["pane_bottom"]), float(params["sides"]))
		)
	panes.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	panes.albedo_color = Color(FLAME.r * GLOW, FLAME.g * GLOW, FLAME.b * GLOW).linear_to_srgb()
	panes.texture_repeat = true
	# The flame burns inside its glass, which would shut its light in: the lantern casts no
	# shadow of its own (its glass and cap colour the light in the shader instead).
	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		if not (String(mesh.name) + String(mesh.get_parent().name)).contains(ASSET):
			continue
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for s in range(mesh.mesh.get_surface_count()):
			var own: Material = mesh.mesh.surface_get_material(s)
			if own != null and own.resource_name == ASSET + "-glass":
				mesh.set_surface_override_material(s, panes)
	set_glass(ImageTexture.create_from_image(Image.load_from_file(assets + by_id[ASSET + "-glass"]["path"])))
	return true


## The lantern's glass: a strip once round it (the core's strip_px), as drafting.gd draws it.
func set_glass(tex: Texture2D) -> void:
	glass = tex
	panes.albedo_texture = tex
	for m in materials:
		m.set_shader_parameter("lantern_glass", tex)


## Where the ray from the flame to `point` (this frame, z south) leaves the lantern, as the
## core's glass_at (map frame, z north): ["glass", u, v], ["cap", u, v], ["base", 0, 0], or []
## at the flame itself.
static func glass_at(p: Dictionary, point: Vector3) -> Array:
	var f: Array = p["flame"]
	var dx := point.x - float(f[0])
	var dy := point.y - float(f[1])
	var dz := -(point.z - float(f[2]))
	var across := sqrt(dx * dx + dz * dz)
	if across < 1e-6:
		if absf(dy) < 1e-12:
			return []
		return ["cap", 0.0, 1.0] if dy > 0.0 else ["base", 0.0, 0.0]
	var sides := int(p["sides"])
	var radius := float(p["radius"])
	var step := TAU / sides
	var apothem := radius * cos(PI / sides)
	var pane := 2.0 * radius * sin(PI / sides)
	var theta := fposmod(atan2(dz, dx), TAU)
	var k := mini(int(floor(theta / step)), sides - 1)
	var normal := (k + 0.5) * step
	var t := apothem / (dx * cos(normal) + dz * sin(normal))
	var y := float(f[1]) + t * dy
	var bottom := float(p["pane_bottom"])
	var top := bottom + float(p["glass"])
	if y < bottom:
		return ["base", 0.0, 0.0]
	if y > top:
		var lowest := atan2(top - float(f[1]), apothem)
		var v := (atan2(dy, across) - lowest) / (PI / 2.0 - lowest)
		return ["cap", theta / TAU, clampf(v, 0.0, 1.0)]
	var s := Vector2(t * dx - radius * cos(k * step), t * dz - radius * sin(k * step)).length()
	return ["glass", (k + minf(s / pane, 1.0)) / sides, (y - bottom) / float(p["glass"])]
