# What Godot's night is made of at the moments asked for, as JSON, for tests/test_night.py:
#   Godot --headless --path godot --script ../tools/godot_night.gd -- <moments, JSON>
extends SceneTree

const Space := preload("res://space.gd")
const Moon := preload("res://moon.gd")
const Lamps := preload("res://lamps.gd")


func _initialize() -> void:
	var out := []
	for m in JSON.parse_string(OS.get_cmdline_user_args()[0]):
		var sun := Space.sun_direction(float(m["hour"]), int(m["day"]), float(m["place"]["latitude"]))
		var mo := Moon.seen_from(m["place"], int(m["year"]), float(m["day"]), float(m["hour"]))
		var n: Dictionary = Moon.night(mo, sun)
		var dir: Vector3 = mo["dir"]
		var as_day := Space.sky_radiance(dir)  # the sky, were the sun where the moon is
		out.append({"moon_altitude": rad_to_deg(asin(dir.y)), "moonlight": n["moonlight"],
			"sky": [n["sky"].x, n["sky"].y, n["sky"].z], "day_sky": [as_day.x, as_day.y, as_day.z],
			"sky_seen": [n["sky_seen"].x, n["sky_seen"].y, n["sky_seen"].z], "eyes": n["eyes"], "stars": n["stars"], "faintest": n["faintest"],
			"lamps": Lamps.night_level(Lamps.night_of(float(m["day"]), float(m["hour"])))})
	print("PL night ", JSON.stringify(out))
	quit()
