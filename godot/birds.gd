# The garden's birds (pl-v2f.7), as the web viewer's (web/src/birds.ts): each plays back its
# round from the layout (core persia/birds.py), sitting on a perch, glancing about and, if
# it feeds on the ground, pecking; or flying a low arc to the next, flapping. The meshes are
# the space glb's bird-<i>-body, -wing-r and -wing-l nodes; this moves them. Time is the sum
# of frame deltas, which --fixed-fps makes exact, so tours and films reproduce.
class_name Birds
extends Node

var birds := []  # the layout's birds
var nodes := []  # per bird: [body, right wing, left wing]
var t := 0.0


func setup(layout: Dictionary, scene: Node3D) -> void:
	birds = layout.get("birds", [])
	for i in birds.size():
		var parts := []
		for part in ["body", "wing-r", "wing-l"]:
			parts.append(scene.find_child("bird-%d-%s" % [i, part], true, false))
		nodes.append(parts)


func _process(delta: float) -> void:
	t += delta
	for i in birds.size():
		var n: Array = nodes[i]
		if n.has(null):
			continue
		var p: Dictionary = pose(birds[i], i, t)
		var b: Dictionary = birds[i]
		var basis := Basis(Vector3.UP, p["yaw"]) * Basis(Vector3(0, 0, 1), p["pitch"])
		var origin: Vector3 = p["at"] + Vector3(0, b["stand"], 0)
		n[0].transform = Transform3D(basis, origin)
		var flying: bool = p["flap"] != null
		n[1].visible = flying
		n[2].visible = flying
		if flying:
			var wing := basis * Basis(Vector3(1, 0, 0), p["flap"])
			n[1].transform = Transform3D(wing, origin)
			n[2].transform = Transform3D(basis * Basis.from_scale(Vector3(1, 1, -1)) * Basis(Vector3(1, 0, 0), p["flap"]), origin)


static func _at(s: Array) -> Vector3:
	return Vector3(s[0], s[1], s[2])


static func _heading(a: Vector3, b: Vector3, fallback: float) -> float:
	var d := b - a
	if Vector2(d.x, d.z).length() < 1e-4:
		return fallback
	return atan2(-d.z, d.x)  # turning +x toward the travel


# Where bird i is at time t: its feet, heading, pitch, and wing angle (null when perched).
# The same arithmetic as web/src/birds.ts pose().
static func pose(b: Dictionary, i: int, time: float) -> Dictionary:
	var stops: Array = b["stops"]
	var n := stops.size()
	var period: float = b["period"]
	var tt := fmod(time, period)
	var k := 0
	for j in n:
		if stops[j][3] <= tt:
			k = j
	var here := _at(stops[k])
	if tt <= stops[k][4]:
		var before := _at(stops[(k - 1 + n) % n])
		var g := floorf(tt * 0.6 + i * 0.37)
		var yaw := _heading(before, here, i * 1.1) + 0.6 * sin(g * 2.1 + i)
		var pitch := 0.0
		if b["pecks"]:
			pitch = -0.7 * pow(maxf(0.0, sin(tt * 2.3 + i * 1.7)), 12.0)
		return {"at": here, "yaw": yaw, "pitch": pitch, "flap": null}
	var next := _at(stops[(k + 1) % n])
	var arrive: float = stops[k + 1][3] if k + 1 < n else period
	var leave: float = stops[k][4]
	var s: float = (tt - leave) / (arrive - leave)
	var d := next - here
	var h := 0.3 + 0.12 * d.length()
	var at: Vector3 = here + d * s + Vector3(0, 4.0 * h * s * (1.0 - s), 0)
	var climb: float = d.y + 4.0 * h * (1.0 - 2.0 * s)
	var pitch := clampf(atan2(climb, maxf(Vector2(d.x, d.z).length(), 0.1)) * 0.6, -0.6, 0.6)
	var flap := 0.5 if s > 0.85 else 0.15 + 0.8 * sin(TAU * float(b["flap_hz"]) * tt + i)
	return {"at": at, "yaw": _heading(here, next, 0.0), "pitch": pitch, "flap": flap}
