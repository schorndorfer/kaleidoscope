# What the eyes settle to (pl-d2t): the daylight of the room you stand in, and, when something
# brighter is in view ahead, mostly that. In the dim vestibule they open to its walls, but
# looking out at the court they close, so it keeps its colours.
#
# Seeing is a fan of rays on the plan, from where you stand to the edge of the walkable area
# (so through doors, and over pools and past columns, which are only holes in it), or to where
# a gaze up or down meets the floor or a ceiling.
extends RefCounted

const SEEN := 0.75  # the share (in stops) of the way to the brighter light, all of it in view
const FAN := deg_to_rad(8.0)  # to each side: what you look at, not all you see
const RAYS := 9
const STEP := 0.4  # m, less than a doorway's depth
const REACH := 12.0  # m
const EYE_HEIGHT := 1.6
const HEADROOM := 2.0  # above the eyes, for a gaze upward

var zones: Array  # [x0, x1, z0, z1, daylight]
var outers: Array[PackedVector2Array] = []
var lamplit: Array = []  # which of them have lamps (their indices)
var dark := 0.0  # 0 by day to 1 at night, the lamps lit (moon.gd's `stars`)
var level := 1.0  # how brightly they burn (lamps.gd level_on)
# The eyes don't make up for the lamps' level above this, so turning them up or down shows; only
# turned lower do they open, toward the room's own night with the lamps out (pl-co2).
const LAMPS_SEEN_FULL := 0.5
var most := 0.0  # the brightest room's daylight: no ray need look further


func _init(zones_: Array, walkable: Array) -> void:
	zones = zones_
	for q in zones:
		most = maxf(most, q[4])
	for w in walkable:
		var ring := PackedVector2Array()
		for p in w["outer"]:
			ring.append(p if p is Vector2 else Vector2(p[0], p[1]))
		outers.append(ring)


# The exposure for eyes at `at` (x, z), looking along yaw (0 toward -z, turning left) and pitch:
# 1/√ of the daylight they settle to (1 outside every room).
func target(at: Vector2, yaw: float, pitch: float) -> float:
	var here := daylight(at)
	if here <= 0.0:
		return 1.0
	var reach := REACH
	if pitch != 0.0:
		reach = minf(reach, (EYE_HEIGHT if pitch < 0.0 else HEADROOM) / tan(absf(pitch)))
	var stops := 0.0
	for i in range(RAYS):
		var a := yaw + FAN * (2.0 * i / (RAYS - 1) - 1.0)
		stops += log(_brightest(at, Vector2(-sin(a), -cos(a)), reach, here) / here) / RAYS
	return 1.0 / sqrt(here * exp(SEEN * stops))


# The daylight of the room at `p`, or 0 outside them all. With its lamps lit, it's the lamps that
# light a room, not its windows: 1, alike in all that have them, whatever their level down to
# LAMPS_SEEN_FULL. Turned lower, the eyes open wider (the stars come back through the door), but
# never further than the room's own night.
func daylight(p: Vector2) -> float:
	for i in range(zones.size()):
		var q: Array = zones[i]
		if p.x >= q[0] and p.x <= q[1] and p.y >= q[2] and p.y <= q[3]:
			return lerpf(q[4], maxf(minf(level / LAMPS_SEEN_FULL, 1.0), q[4]), dark) if dark > 0.0 and _has_lamps(i) else float(q[4])
	return 0.0


func _has_lamps(zone: int) -> bool:
	return lamplit.any(func(i: float) -> bool: return int(i) == zone)


func _brightest(at: Vector2, dir: Vector2, reach: float, here: float) -> float:
	var best := here
	var d := STEP
	while d <= reach and best < most:
		var p := at + dir * d
		if not _open(p):
			break
		best = maxf(best, daylight(p))
		d += STEP
	return best


func _open(p: Vector2) -> bool:
	for ring in outers:
		if Geometry2D.is_point_in_polygon(p, ring):
			return true
	return false
