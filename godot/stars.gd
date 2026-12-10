# The real night sky (pl-gdo.3): the Bright Star Catalogue (Hoffleit & Warren 1991, built by
# core/stars.py into sky/stars.bin) over the world beyond the hub's gate, at a day and solar hour, and
# the Milky Way along the galactic plane (night_sky.gdshader). The sky turns with sidereal time
# taken from the project's own sun, as core/stars.py does, so a star where the sun is stands
# exactly where the sun does (tests/test_stars.py checks the core; --check_sky checks this).
#
# A child of the scene: build() returns the Sky for the scene's Environment; the stars follow
# the camera, far off, so walls in front of them hide them. Over a world (pl-df8) they join its own
# sky instead: build_over(), then show_at() as its hour changes.
extends Node3D

const RADIUS := 800.0  # within the camera's far plane, beyond anything in a room
const OBLIQUITY := 23.44

var day := 172.0
var hour := 22.0
var latitude := 0.0  # the world's, set before build()
var speed := 1.0  # sky seconds per real second
var star_material: ShaderMaterial
var sky_material: ShaderMaterial
var galactic := Basis()  # equatorial -> galactic


# Local sidereal time as an angle: the sun's right ascension (for the project's declination,
# 23.44° sin λ) plus its hour angle.
static func sidereal_angle(d: float, h: float) -> float:
	var lam := 2.0 * PI * (d + 10.0) / 365.0 - PI / 2.0
	var eps := deg_to_rad(OBLIQUITY)
	return atan2(cos(eps) * sin(lam), cos(lam)) + deg_to_rad(15.0 * (h - 12.0))


# Equatorial unit vector (x: RA 0, z: north pole) -> world direction (y up, x east, z south).
static func horizon_basis(d: float, h: float, lat: float) -> Basis:
	var phi := deg_to_rad(lat)
	# In the renderers' right-handed frame, z south (core/frame.py, pl-5xc): the meridian's
	# point on the equator stands south, the pole north (−z).
	var meridian := Vector3(0.0, cos(phi), sin(phi))
	var pole := Vector3(0.0, sin(phi), -cos(phi))
	return Basis(meridian, Vector3(1.0, 0.0, 0.0), pole) * Basis(Vector3(0.0, 0.0, 1.0), -sidereal_angle(d, h))


# Where a star stands (altitude, azimuth from north through east, degrees): for --check_sky,
# against the core's numbers.
static func altitude_azimuth(ra: float, dec: float, d: float, h: float, lat: float) -> Vector2:
	var a := deg_to_rad(ra)
	var e := deg_to_rad(dec)
	var v := horizon_basis(d, h, lat) * Vector3(cos(e) * cos(a), cos(e) * sin(a), sin(e))
	return Vector2(rad_to_deg(asin(v.y)), fposmod(rad_to_deg(atan2(v.x, -v.z)), 360.0))


func build(assets: String) -> Sky:
	_build_stars(assets)
	sky_material = ShaderMaterial.new()
	sky_material.shader = load("res://night_sky.gdshader")
	var sky := Sky.new()
	sky.sky_material = sky_material
	sky.radiance_size = Sky.RADIANCE_SIZE_32  # nothing reflects it; keep its upkeep small
	_turn()
	return sky


# Over a world, whose sky (day_sky.gdshader) and clock they follow.
func build_over(assets: String, sky: ShaderMaterial) -> void:
	_build_stars(assets)
	star_material.set_shader_parameter("clouded", 1.0)
	sky_material = sky
	speed = 0.0


# The world's hour, how bright (0: day), and the faintest magnitude seen.
func show_at(d: float, h: float, bright: float, faintest: float) -> void:
	day = d
	hour = h
	visible = bright > 0.0
	set_process(visible)
	star_material.set_shader_parameter("brightness", bright)
	star_material.set_shader_parameter("limit_mag", faintest)
	# The band is as faint as the faintest stars: gone in a full moon's light.
	sky_material.set_shader_parameter("milky_way", bright * smoothstep(5.5, 6.5, faintest))


func _build_stars(assets: String) -> void:
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets + "manifest.json"))
	var entry: Dictionary = {}
	for a in manifest["assets"]:
		if a["kind"] == "stars":
			entry = a
	var p: Dictionary = entry["params"]
	var g: Array = p["galactic"]  # rows
	galactic = Basis(Vector3(g[0][0], g[1][0], g[2][0]), Vector3(g[0][1], g[1][1], g[2][1]),
		Vector3(g[0][2], g[1][2], g[2][2]))
	var f := FileAccess.get_file_as_bytes(assets + String(entry["path"])).to_float32_array()
	var count: int = p["count"]

	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var uv2s := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	verts.resize(count * 4)
	uvs.resize(count * 4)
	uv2s.resize(count * 4)
	colors.resize(count * 4)
	indices.resize(count * 6)
	var corners := [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]
	for i in range(count):
		var o := i * 7
		var dir := Vector3(f[o], f[o + 1], f[o + 2]) * RADIUS
		var seed := fposmod(sin(float(i) * 12.9898) * 43758.5453, 1.0)
		var mag_seed := Vector2(f[o + 3], seed)
		var c := Color(f[o + 4], f[o + 5], f[o + 6])
		for k in range(4):
			verts[i * 4 + k] = dir
			uvs[i * 4 + k] = corners[k]
			uv2s[i * 4 + k] = mag_seed
			colors[i * 4 + k] = c
		var b := i * 4
		var q := i * 6
		indices[q] = b; indices[q + 1] = b + 1; indices[q + 2] = b + 2
		indices[q + 3] = b; indices[q + 4] = b + 2; indices[q + 5] = b + 3
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_TEX_UV2] = uv2s
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	star_material = ShaderMaterial.new()
	star_material.shader = load("res://stars.gdshader")
	var stars := MeshInstance3D.new()
	stars.mesh = mesh
	stars.material_override = star_material
	stars.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	stars.extra_cull_margin = RADIUS
	add_child(stars)


func set_brightness(b: float) -> void:
	star_material.set_shader_parameter("brightness", b)
	sky_material.set_shader_parameter("brightness", b)


func _turn() -> void:
	var horizon := horizon_basis(day, hour, latitude)
	transform.basis = horizon
	sky_material.set_shader_parameter("to_galactic", galactic * horizon.inverse())


func _process(delta: float) -> void:
	hour += delta * speed / 3600.0  # the sky's clock runs on, past midnight into the next day
	if hour >= 24.0:
		hour -= 24.0
		day = fposmod(day + 1.0, 365.0)
	_turn()
	var camera := get_viewport().get_camera_3d()
	if camera:
		global_position = camera.global_position
