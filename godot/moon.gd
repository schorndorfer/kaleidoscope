# The moon over the courts (pl-2rl.3), as core/moon.py computes it: Paul Schlyter's method
# (https://stjarnhimlen.se/comp/ppcomp.html: mean elements, Kepler's equation, the twelve
# longitude, five latitude and two distance perturbations, parallax, phase), for a year (the
# world's, or --year), a day of the year and a local solar hour at the world's place. Placed among the stars by their own sidereal clock (stars.gd), from the
# project's sun. --check_moon in world.gd prints it; tests/test_renderer_skies.py compares it with
# the core.
extends RefCounted

const Stars := preload("res://stars.gd")
const Space := preload("res://space.gd")
const MEAN_DISTANCE := 60.2666  # Earth radii


static func _rev(x: float) -> float:
	return fposmod(x, 360.0)


static func _sind(x: float) -> float:
	return sin(deg_to_rad(x))


static func _cosd(x: float) -> float:
	return cos(deg_to_rad(x))


static func _kepler(m: float, e: float) -> float:
	var ecc := m + rad_to_deg(e) * _sind(m) * (1.0 + e * _cosd(m))
	for i in range(20):
		var step := (ecc - rad_to_deg(e) * _sind(ecc) - m) / (1.0 - e * _cosd(ecc))
		ecc -= step
		if absf(step) < 1e-7:
			break
	return ecc


# Schlyter's day number: days since 2000 Jan 0.0 UT, for a year, day of the year, UT hours.
static func day_number(year: int, day_of_year: float, ut_hours: float) -> float:
	var jan1 := Time.get_unix_time_from_datetime_dict({"year": year, "month": 1, "day": 1})
	var y2k := Time.get_unix_time_from_datetime_dict({"year": 1999, "month": 12, "day": 31})
	return (jan1 - y2k) / 86400.0 + (day_of_year - 1.0) + ut_hours / 24.0


static func at(d: float) -> Dictionary:
	var ws := 282.9404 + 4.70935e-5 * d
	var es := 0.016709 - 1.151e-9 * d
	var ms := _rev(356.0470 + 0.9856002585 * d)
	var ecl := 23.4393 - 3.563e-7 * d
	var ea := _kepler(ms, es)
	var sun_lon := _rev(rad_to_deg(atan2(sqrt(1.0 - es * es) * _sind(ea), _cosd(ea) - es)) + ws)

	var n := _rev(125.1228 - 0.0529538083 * d)
	var i := 5.1454
	var w := _rev(318.0634 + 0.1643573223 * d)
	var a := 60.2666
	var e := 0.054900
	var m := _rev(115.3654 + 13.0649929509 * d)
	var ecc := _kepler(m, e)
	var xv := a * (_cosd(ecc) - e)
	var yv := a * (sqrt(1.0 - e * e) * _sind(ecc))
	var v := rad_to_deg(atan2(yv, xv))
	var r := sqrt(xv * xv + yv * yv)
	var xh := r * (_cosd(n) * _cosd(v + w) - _sind(n) * _sind(v + w) * _cosd(i))
	var yh := r * (_sind(n) * _cosd(v + w) + _cosd(n) * _sind(v + w) * _cosd(i))
	var zh := r * (_sind(v + w) * _sind(i))
	var lon := rad_to_deg(atan2(yh, xh))
	var lat := rad_to_deg(atan2(zh, sqrt(xh * xh + yh * yh)))

	var ls := ms + ws
	var lm := m + w + n
	var dd := lm - ls
	var f := lm - n
	lon += (-1.274 * _sind(m - 2 * dd) + 0.658 * _sind(2 * dd) - 0.186 * _sind(ms)
		- 0.059 * _sind(2 * m - 2 * dd) - 0.057 * _sind(m - 2 * dd + ms) + 0.053 * _sind(m + 2 * dd)
		+ 0.046 * _sind(2 * dd - ms) + 0.041 * _sind(m - ms) - 0.035 * _sind(dd)
		- 0.031 * _sind(m + ms) - 0.015 * _sind(2 * f - 2 * dd) + 0.011 * _sind(m - 4 * dd))
	lat += (-0.173 * _sind(f - 2 * dd) - 0.055 * _sind(m - f - 2 * dd) - 0.046 * _sind(m + f - 2 * dd)
		+ 0.033 * _sind(f + 2 * dd) + 0.017 * _sind(2 * m + f))
	r += -0.58 * _cosd(m - 2 * dd) - 0.46 * _cosd(2 * dd)
	lon = _rev(lon)

	var xg := r * _cosd(lon) * _cosd(lat)
	var yg := r * _sind(lon) * _cosd(lat)
	var zg := r * _sind(lat)
	var ye := yg * _cosd(ecl) - zg * _sind(ecl)
	var ze := yg * _sind(ecl) + zg * _cosd(ecl)
	var ra := _rev(rad_to_deg(atan2(ye, xg)))
	var dec := rad_to_deg(atan2(ze, sqrt(xg * xg + ye * ye)))
	var elong := rad_to_deg(acos(clampf(_cosd(sun_lon - lon) * _cosd(lat), -1.0, 1.0)))
	var fv := 180.0 - elong
	return {"lon": lon, "lat": lat, "distance": r, "ra": ra, "dec": dec, "sun_lon": sun_lon,
		"phase_angle": fv, "illuminated": (1.0 + _cosd(fv)) / 2.0}


# The moon at a day and local solar hour from a world's place (the manifest's): its direction (topocentric: lowered by
# parallax), its light against a full moon's, its apparent radius (radians), and which way
# the celestial north lies across its disc (lunar north, near enough).
static func seen_from(place: Dictionary, year: int, day: float, hour: float) -> Dictionary:
	# The project's 365-day count (day 60 is 1 March) into the year's own (core/moon.calendar_day).
	var leap := year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
	var own := day + 1.0 if leap and day >= 60.0 else day
	var mo := at(day_number(year, own, hour - float(place["longitude"]) / 15.0))
	var horizon := Stars.horizon_basis(day, hour, float(place["latitude"]))
	var ra := deg_to_rad(mo["ra"])
	var de := deg_to_rad(mo["dec"])
	var v := horizon * Vector3(cos(de) * cos(ra), cos(de) * sin(ra), sin(de))
	var alt := asin(clampf(v.y, -1.0, 1.0))
	alt -= asin(1.0 / float(mo["distance"])) * cos(alt)
	var across := Vector2(v.x, v.z).normalized()
	var dir := Vector3(cos(alt) * across.x, sin(alt), cos(alt) * across.y)
	var pole := horizon * Vector3(0, 0, 1)
	var up := (pole - pole.dot(dir) * dir).normalized()
	var fv: float = mo["phase_angle"]
	var mag := 5.0 * log(float(mo["distance"]) / MEAN_DISTANCE) / log(10.0) + 0.026 * fv + 4.0e-9 * pow(fv, 4.0)
	mo["dir"] = dir
	mo["up"] = up
	mo["light"] = pow(10.0, -0.4 * mag)
	mo["radius"] = deg_to_rad(1873.7 * 60.0 / float(mo["distance"]) / 3600.0 / 2.0)  # d = 1873.7" * 60 / r
	return mo


# --- In the world: the disc in the sky (moon.gdshaderinc) and the moon's light on the courts.

# A full moon's light, against the sun's 5/π: far more than the true ~1/400 000, standing for
# eyes long adapted to the dark (as night scenes are drawn), cool as night vision sees it.
const FULL_MOON_ENERGY := 0.07
const TINT := Color(0.62, 0.78, 1.0)
const NIGHT_GLOW := 0.6  # the lit face's radiance at night, in the sky shader's units
const SHADE := 0.4  # the sky's light in moonlit shade, against its share by day
const SKY_SEEN := Vector3(0.03, 0.045, 0.065)  # and the sky as seen, darker still (night())
const COOL := Vector3(0.8, 1.0, 1.25)  # the shade, bluer than by day
const NIGHT_EYES := 6.0  # how much further the eyes open at night than by day
const STARLIGHT := 0.01  # a moonless night's sky, against the day's: again far more than the true
const DAY_GLOW := 0.35  # by day, against the sky's: a full moon is about a third as bright


static func build(assets: String, sky: ShaderMaterial) -> void:
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(assets + "manifest.json"))
	for a in manifest["assets"]:
		if a["kind"] == "moon":
			var image := Image.load_from_file(assets + String(a["path"]))
			image.generate_mipmaps()
			sky.set_shader_parameter("moon_albedo", ImageTexture.create_from_image(image))
			sky.set_shader_parameter("moon_albedo_mean", float(a["params"]["mean"]))


static func add_light(parent: Node) -> DirectionalLight3D:
	var light := DirectionalLight3D.new()
	light.light_color = TINT
	light.shadow_enabled = true
	light.directional_shadow_max_distance = 80.0
	light.shadow_bias = 0.02
	light.shadow_normal_bias = 0.5
	light.visible = false
	parent.add_child(light)
	return light


# The night (pl-df8), for a moon (seen_from) and a sun: the moon's strength; the sky's radiance,
# which lights the shade; how far the eyes open; how far the stars are out (0 to 1), and the
# faintest magnitude seen. All as by day until the sun is down.
static func night(mo: Dictionary, toward_sun: Vector3) -> Dictionary:
	var dir: Vector3 = mo["dir"]
	var alt := rad_to_deg(asin(clampf(dir.y, -1.0, 1.0)))
	var sun_elev := rad_to_deg(asin(clampf(toward_sun.y, -1.0, 1.0)))
	var down := 1.0 - smoothstep(-6.0, 0.0, sun_elev)
	var dark := 1.0 - smoothstep(-12.0, -2.0, sun_elev)
	var dusk := 1.0 - smoothstep(-7.0, 3.0, sun_elev)  # the eyes open as the light goes
	var full: float = FULL_MOON_ENERGY * float(mo["light"]) * down
	# Air scatters moonlight as it does sunlight, so the true moonlit sky is the sky the sun would
	# make from there, in the moon's proportion to the sun. Drawn so, at eyes this open, night is
	# an overcast day, as in a long exposure. So, as films do: less of it in the shade, which
	# stays deep but readable, and a sky darker than the ground the moon lights, for the stars.
	var moonlit := Space.sky_radiance(dir) * (full / (5.0 / PI))
	var starlit := Space.sky_radiance(Vector3.UP) * STARLIGHT * dusk
	# A full moon truly hides all but the brightest; here only the faintest magnitude of them.
	var up := smoothstep(0.0, 20.0, alt)
	return {"moonlight": full * smoothstep(0.0, 8.0, alt), "sky": (moonlit * SHADE + starlit) * COOL,
		"sky_seen": (moonlit + starlit) * SKY_SEEN, "eyes": pow(NIGHT_EYES, dusk),
		"stars": dark, "faintest": 6.5 - clampf(float(mo["light"]), 0.0, 1.0) * up}


# Place the moon for the hour: its disc, its light, and (once the sun is down and the moon
# up) the surfaces' key direction, so moonlight comes through the glass, the recesses and
# the clouds just as the sun's does. Returns the moon (seen_from) for the caption.
static func show(
	light: DirectionalLight3D, sky: ShaderMaterial, materials: Array, bakes: Dictionary,
	year: int, day: float, hour: float, toward_sun: Vector3, place: Dictionary
) -> Dictionary:
	var mo := seen_from(place, year, day, hour)
	var dir: Vector3 = mo["dir"]
	var alt := rad_to_deg(asin(clampf(dir.y, -1.0, 1.0)))
	var sun_elev := rad_to_deg(asin(clampf(toward_sun.y, -1.0, 1.0)))
	var dusk := 1.0 - smoothstep(-6.0, 20.0, sun_elev)  # as the sky's daylight ramp
	# From the moon toward the sun: the phase angle from the ephemeris, turned toward the sun
	# as it stands in this sky.
	var fv := deg_to_rad(float(mo["phase_angle"]))
	var across := toward_sun - toward_sun.dot(dir) * dir
	across = across.normalized() if across.length() > 1e-6 else Vector3(mo["up"])
	var moon_sun := -cos(fv) * dir + sin(fv) * across
	var sky_lum := Vector3(0.2126, 0.7152, 0.0722).dot(Space.sky_radiance(toward_sun))
	var tonight := night(mo, toward_sun)
	var glow := DAY_GLOW * sky_lum + NIGHT_GLOW * dusk * dusk / float(tonight["eyes"])
	var above := smoothstep(-0.5, 0.5, alt)
	sky.set_shader_parameter("moon_dir", dir)
	sky.set_shader_parameter("moon_up", mo["up"])
	sky.set_shader_parameter("moon_sun", moon_sun)
	sky.set_shader_parameter("moon_radius", mo["radius"])
	sky.set_shader_parameter("moon_glow", glow * above)
	sky.set_shader_parameter("moon_earthshine", 0.012 * (1.0 - float(mo["illuminated"])) * dusk)
	sky.set_shader_parameter("moon_sky_light", 0.03 * float(mo["light"]) * dusk * above / float(tonight["eyes"]))
	# The light: on only once the sun is down, rising from the horizon as the sun's does.
	var strength: float = tonight["moonlight"]
	light.visible = sun_elev <= 0.0 and strength > 1e-5
	if light.visible:
		var up := Vector3.UP if absf(dir.y) < 0.99 else Vector3.FORWARD
		light.look_at_from_position(Vector3.ZERO, -dir, up)
		light.light_energy = strength
	# The sky's light, on what stands open to it and (its bake) in the rooms.
	var sky_light: Vector3 = Space.sky_radiance(toward_sun) + tonight["sky"]
	sky.set_shader_parameter("night_radiance", tonight["sky_seen"])
	var params := {"sky_radiance": sky_light}
	if light.visible:
		params["sun_dir"] = dir
	if not bakes.is_empty():
		var w: Vector4 = Space.probe_weights(bakes, toward_sun)["probe_weight"]
		if light.visible:
			# Its bounce: the bakes are linear in the light, so the moon's is the sun's bake for
			# the moon's direction, scaled to its strength.
			var sky_share := w.w
			params.merge(Space.probe_weights(bakes, dir))
			w = params["probe_weight"]
			w *= strength / (5.0 / PI) / maxf(smoothstep(0.0, 8.0, alt), 1e-6)
			w.w = sky_share
		w.w += float(tonight["sky"].y) / Space.sky_radiance(Vector3.UP).y
		params["probe_weight"] = w
	for m in materials:
		for key in params:
			m.set_shader_parameter(key, params[key])
	mo.merge(tonight)
	return mo


# Its phase in words, for the caption.
static func phase_name(mo: Dictionary) -> String:
	var lit: float = mo["illuminated"]
	var waxing := fposmod(float(mo["lon"]) - float(mo["sun_lon"]), 360.0) < 180.0
	if lit < 0.03:
		return "new moon"
	if lit > 0.97:
		return "full moon"
	if absf(lit - 0.5) < 0.06:
		return "first quarter" if waxing else "last quarter"
	if lit < 0.5:
		return "waxing crescent" if waxing else "waning crescent"
	return "waxing gibbous" if waxing else "waning gibbous"
