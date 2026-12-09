# The water's mirror (pl-s92.1), as the web's ReflectiveSurface (web/src/floor.ts): a camera
# reflected under the water plane renders the scene into a texture, which the water shows
# (space.gdshaderinc). It replaces SSR on the water, which could only reflect what was on
# screen: the dome and the sky above the frame, the far arcade behind a tree.
#
# One mirror serves the pool nearest the eye, its plane moved to that pool's water when you
# walk to another (the court's, the hammam's). It follows the camera that is drawing: the
# film's, when a film renders offscreen, else the window's. The mirror draws at half the
# picture's size (--mirror_scale), in HDR and untoned (its own copy of the environment, linear,
# exposure 1, no glow), since the water's light goes through the picture's tone mapping again.
class_name WaterMirror
extends Node

const MIRROR_LAYER := 1 << 19  # space.gdshaderinc MIRROR_LAYER: cut away what's under the water

var heights := []  # per pool: [x, z, water height]
var materials: Array = []  # every space material (the clip height), the water's among them
var waters: Array = []  # the water's materials
var viewport: SubViewport
var camera: Camera3D
var film_camera: Camera3D  # set when a film renders offscreen
var scale := 0.5
var height := -1.0e6
var t := 0.0  # the water's clock (frame deltas: exact under --fixed-fps)
var rings: Array[Vector3] = []  # the ripples: x, z, start (space.gdshaderinc water_slope)
var next_ring := 0


func setup(layout: Dictionary, lit: Dictionary, env: Environment, mirror_scale: float = 0.5) -> bool:
	for p in layout.get("pools", []):
		heights.append([p["center"][0], p["center"][1], float(p.get("base", 0.0)) + float(p["water_level"])])
	if heights.is_empty():
		return false
	materials = lit["materials"]
	scale = mirror_scale
	viewport = SubViewport.new()
	viewport.use_hdr_2d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	viewport.msaa_3d = Viewport.MSAA_DISABLED
	add_child(viewport)
	camera = Camera3D.new()
	camera.cull_mask = 0xFFFFF  # everything, and the mirror's layer
	var mine := env.duplicate() as Environment
	mine.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	mine.tonemap_exposure = 1.0
	mine.glow_enabled = false
	mine.ssr_enabled = false
	mine.ssao_enabled = false
	camera.environment = mine
	viewport.add_child(camera)
	camera.current = true
	for m in materials:
		if m.get_shader_parameter("is_water"):
			waters.append(m)
			m.set_shader_parameter("mirror_tex", viewport.get_texture())
	process_priority = 100  # after the walker and the tour have moved the camera
	for i in 8:
		rings.append(Vector3(0, 0, -1.0e3))
	return true


# A ring of ripples spreading from (x, z), now (a pebble: pl-s92.3; a tour's "drops").
func drop(x: float, z: float) -> void:
	rings[next_ring] = Vector3(x, z, t)
	next_ring = (next_ring + 1) % rings.size()


func _process(delta: float) -> void:
	t += delta
	for m in waters:
		m.set_shader_parameter("water_time", t)
		m.set_shader_parameter("ripples", PackedVector3Array(rings))
	var source := film_camera if film_camera else get_viewport().get_camera_3d()
	if source == null:
		return
	source.cull_mask &= ~MIRROR_LAYER
	var eye := source.global_position
	# The pool nearest the eye.
	var best := 1.0e9
	var h := height
	for p in heights:
		var d := Vector2(eye.x - p[0], eye.z - p[1]).length() + 4.0 * absf(eye.y - p[2])
		if d < best:
			best = d
			h = p[2]
	if h != height:
		height = h
		for m in materials:
			m.set_shader_parameter("mirror_clip", height)
	var size := Vector2(source.get_viewport().size) * scale
	viewport.size = Vector2i(maxi(int(size.x), 16), maxi(int(size.y), 16))
	# Reflect the eye and its frame in the plane y = height.
	var t := source.global_transform
	var flip := func(v: Vector3) -> Vector3: return Vector3(v.x, -v.y, v.z)
	var at := Vector3(eye.x, 2.0 * height - eye.y, eye.z)
	var forward: Vector3 = flip.call(-t.basis.z)
	var up: Vector3 = flip.call(t.basis.y)
	camera.global_transform = Transform3D(Basis.looking_at(forward, up), at)
	camera.fov = source.fov + 6.0  # a margin, for the ripples to look past the frame's edge
	camera.near = source.near
	camera.far = source.far
	camera.keep_aspect = source.keep_aspect
	var vp := Projection(camera.get_camera_projection()) * Projection(camera.global_transform.affine_inverse())
	for m in waters:
		m.set_shader_parameter("mirror_vp", vp)
