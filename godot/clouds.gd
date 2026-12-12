# The clouds over the open courts (pl-2rl.1): drives the cloud field's global shader uniforms
# (clouds.gdshaderinc) from the sky's clock, as core/weather.py defines the field. The drift is
# worked out here in double precision and handed over wrapped into one texture repeat (at day
# 172 the clock is 1.5e7 s, too much for a shader's float32). The cover's threshold comes from
# the manifest's table, measured from the field so cover is the share of the sky in cloud.
extends Node

var params := {}
var image: Image
var cover := 0.3
var elapsed := 0.0  # seconds the scene has run: the clouds drift on between hours
var share := 1.0  # the sun's share at the eye, as update last found it
const RUSH := 40.0  # how much faster the field drifts while clearing the sun
var _clearing := {}  # {t, ramp} while clear_sun works


## Speed the field's drift up, easing in over `seconds`, until the sun's share at the eye is
## 0.95 or more, then back to the wind's own speed: a real cloud drifting off the sun, never
## one staged (pl-0z9.4, as the web's clouds.ts). Gives up after three times `seconds`.
func clear_sun(seconds: float) -> void:
	if share < 0.95:
		_clearing = {"t": 0.0, "ramp": seconds}


func build(assets: String, cover_arg: float) -> void:
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets + "manifest.json"))
	for a in manifest["assets"]:
		if a["kind"] == "clouds":
			params = a["params"]
			image = Image.load_from_file(assets + String(a["path"]))
	cover = float(params["cover"]) if cover_arg < 0.0 else cover_arg  # below 0: the default
	image.generate_mipmaps()
	var tex := ImageTexture.create_from_image(image)
	RenderingServer.global_shader_parameter_set("cloud_noise", tex)
	var s: Array = params["scales"]
	var w: Array = params["weights"]
	RenderingServer.global_shader_parameter_set("cloud_shape",
		Vector4(params["height"], 1.0 / s[0], 1.0 / s[1], params["softness"]))
	RenderingServer.global_shader_parameter_set("cloud_mix",
		Vector4(w[0], w[1], threshold(cover), params["shadow"]))


# The threshold for a cover, between the manifest table's steps (core/weather.threshold_for).
func threshold(c: float) -> float:
	var t: Array = params["thresholds"]
	var steps := t.size() - 1
	var f := clampf(c, 0.0, 1.0) * steps
	var i := mini(int(f), steps - 1)
	return lerpf(t[i], t[i + 1], f - i)


# Each scale's drift at the sky's clock (core/weather.drift_offsets), in repeats, 0..1.
func offsets(day: float, hour: float) -> Vector4:
	var seconds := (day * 24.0 + hour) * 3600.0 + elapsed
	var wind: Array = params["wind"]
	var s: Array = params["scales"]
	var sp: Array = params["speeds"]
	var out := Vector4()
	for k in range(2):
		out[2 * k] = fposmod(fmod(wind[0] * sp[k] * seconds / s[k], 1.0), 1.0)
		out[2 * k + 1] = fposmod(fmod(wind[1] * sp[k] * seconds / s[k], 1.0), 1.0)
	return out


# The 16-bit noise from its two channels (core/weather.cloud_image), at a texel.
func _noise(x: int, y: int) -> float:
	var c := image.get_pixel(x, y)
	return (c.r * 65280.0 + c.g * 255.0) / 65535.0


func _texel(x: float, y: float) -> float:
	var n := image.get_width()
	var x0 := floori(x)
	var y0 := floori(y)
	var fx := x - x0
	var fy := y - y0
	var a := lerpf(_noise(posmod(x0, n), posmod(y0, n)), _noise(posmod(x0 + 1, n), posmod(y0, n)), fx)
	var b := lerpf(_noise(posmod(x0, n), posmod(y0 + 1, n)), _noise(posmod(x0 + 1, n), posmod(y0 + 1, n)), fx)
	return lerpf(a, b, fy)


# Cloud density at a point of the layer (core/weather.cloud_density), on the CPU.
func density(x: float, z: float, o: Vector4) -> float:
	var n := image.get_width()
	var s: Array = params["scales"]
	var w: Array = params["weights"]
	var v := 0.0
	for k in range(2):
		var u: float = x / s[k] - o[2 * k]
		var vv: float = z / s[k] - o[2 * k + 1]
		v += w[k] * _texel(u * n - 0.5, vv * n - 0.5)
	var t := threshold(cover)
	var soft: float = params["softness"]
	return smoothstep(t - soft, t + soft, v)


# Set the field for the sky's day and hour; returns the share of the sun reaching `eye`.
func update(day: float, hour: float, delta: float, toward_sun: Vector3, eye: Vector3) -> float:
	# Clearing the sun (clear_sun): the same clouds on the same wind, only faster for a while.
	var rate := 1.0
	if not _clearing.is_empty():
		_clearing["t"] += delta
		var s := minf(_clearing["t"] / _clearing["ramp"], 1.0)
		rate = 1.0 + (RUSH - 1.0) * s * s * (3.0 - 2.0 * s)
		if share >= 0.95 or _clearing["t"] > 3.0 * _clearing["ramp"]:
			_clearing = {}
	elapsed += delta * rate
	var o := offsets(day, hour)
	RenderingServer.global_shader_parameter_set("cloud_offsets", o)
	share = 1.0
	if toward_sun.y > 1e-4 and cover > 0.0:
		var t: float = (float(params["height"]) - eye.y) / toward_sun.y
		share = 1.0 - float(params["shadow"]) * density(eye.x + t * toward_sun.x, eye.z + t * toward_sun.z, o)
	RenderingServer.global_shader_parameter_set("cloud_bounce", share)
	return share
