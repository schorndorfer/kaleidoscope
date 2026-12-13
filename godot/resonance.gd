# The first resonance's light test (pl-0z9.4), ported from persia/resonance.py, which is the
# reference: tests/test_resonance.py holds this to it. Points on the back wall of the Glass
# Hall's niche are traced towards the sun, through the east wall, into the glass picture, and
# asked which star of each set window's pattern lights them; the niche answers a whole,
# centred, eight-pointed star. In the renderers' frame (x east, y up, z south).
extends RefCounted

const Drafting = preload("res://drafting.gd")
const Space = preload("res://space.gd")

## What the trace needs of the hall, from the layout, the hall-window asset's params (with the
## niche and the trigger's numbers, as persia/resonance.py `port_params` exports them: in plan,
## z north), its three pictures (mask, frame, frame with open heads: RGBA images), the drafting
## data and the world's latitude; {} if the layout has no east glass in its hall.
static func hall(layout: Dictionary, params: Dictionary, mask: Image, frame: Image, head: Image, draft: Dictionary, latitude: float) -> Dictionary:
	if not params.has("niche"):
		return {}
	for room in layout["rooms"]:
		if room["id"] != "hall":
			continue
		for wall in room["walls"]:
			for o in wall["openings"]:
				if o["id"] != "hall-east-glass" or o.get("panel") == null:
					continue
				var arches := []
				for ring in o["outlines"]:
					var pts := PackedVector2Array()
					for q in ring:
						pts.append(Vector2(q[0], q[1]))
					arches.append(pts)
				var pl: Dictionary = wall["plane"]
				var strips := []
				for s in params.get("windows", []):
					strips.append(Vector2(float(s["u0"]), float(s["u1"])))
				for im in [mask, frame, head]:
					if im.get_format() != Image.FORMAT_RGBA8:
						im.convert(Image.FORMAT_RGBA8)
				return {
					"origin": _v3(pl["origin"]), "u": _v3(pl["u"]), "v": _v3(pl["v"]), "normal": _v3(pl["normal"]),
					"arches": arches, "x0": float(o["panel"]["x0"]), "y1": float(o["panel"]["y1"]),
					"px_per_m": float(params["px_per_m"]), "w": mask.get_width(), "h": mask.get_height(),
					"strips": strips, "columns": layout["columns"], "solids": layout.get("massing", []),
					"mask": mask.get_data(), "frame": frame.get_data(), "head": head.get_data(),
					"draft": draft, "at": Vector2(params["origin"][0], params["origin"][1]),
					"radius": float(params["star_radius_px"]) * float(params["px_per_m"]) / float(params["reference_px_per_m"]),
					"stars": {}, "niche": params["niche"], "latitude": latitude,
				}
	return {}


static func _v3(a: Array) -> Vector3:
	return Vector3(a[0], a[1], a[2])


## The point `s` metres round the back wall from its middle (+ north), at height `y`.
static func _on_wall(n: Dictionary, s: float, y: float) -> Vector3:
	var r: float = n["radius"]
	var phi := s / r
	return Vector3(float(n["mouth_x"]) - r * cos(phi), y, -(float(n["z"]) + r * sin(phi)))


## The core (the middle, four round it and eight round its body) and the ring of points on the
## back wall.
static func niche_points(n: Dictionary, height: float) -> Dictionary:
	var core := [_on_wall(n, 0.0, height)]
	var cr: float = n["core_radius"]
	var br: float = n["body_radius"]
	var rr: float = n["ring_radius"]
	for i in 4:
		var a := i * PI / 2.0
		core.append(_on_wall(n, cr * cos(a), height + cr * sin(a)))
	for i in 8:
		var a := i * PI / 4.0
		core.append(_on_wall(n, br * cos(a), height + br * sin(a)))
	var ring := []
	for i in 8:
		var a := i * PI / 4.0
		ring.append(_on_wall(n, rr * cos(a), height + rr * sin(a)))
	return {"core": core, "ring": ring}


## [strip (0 the northernmost), u, v] in the glass picture the sun reaches `p` through; [] if no
## glass: the door, the wall, the wood, or a sun not yet up. `open_heads`: strips set at the table.
static func through_glass(h: Dictionary, sun: Vector3, p: Vector3, open_heads: Dictionary) -> Array:
	var ni: Dictionary = h["niche"]
	if sun.x <= 0.0 or rad_to_deg(asin(sun.y)) <= float(ni["seeing_elevation"]):
		return []
	var t := (float(ni["mouth_x"]) - p.x) / sun.x  # in through the niche's mouth, under its hood
	if absf(-(p.z + t * sun.z) - float(ni["z"])) > float(ni["radius"]) * 0.98 or p.y + t * sun.y > float(ni["hood_spring"]):
		return []
	var n: Vector3 = h["normal"]
	var o: Vector3 = h["origin"]
	var facing := sun.dot(n)
	if facing >= -0.02:
		return []
	var q := p + sun * ((o - p).dot(n) / facing) - o
	var x := q.dot(h["u"])
	var y := q.dot(h["v"])
	var u := (x - float(h["x0"])) * float(h["px_per_m"])
	var v := (float(h["y1"]) - y) * float(h["px_per_m"])
	var w: int = h["w"]
	if not (u >= 0.0 and u < w and v >= 0.0 and v < int(h["h"])):
		return []
	var strip := -1
	for k in h["strips"].size():
		var s: Vector2 = h["strips"][k]
		if s.x * w <= u and u < s.y * w:
			strip = k
	if strip < 0:
		return []
	var arch: PackedVector2Array = h["arches"][0]
	for ring in h["arches"]:
		if absf(_middle(ring) - x) < absf(_middle(arch) - x):
			arch = ring
	if not lit_through(p, sun, h, arch):
		return []
	var i := (int(v) * w + int(u)) * 4 + 3
	var wood: PackedByteArray = h["head"] if open_heads.has(strip) else h["frame"]
	if h["mask"][i] == 0 or wood[i] > 0:
		return []
	return [strip, u, v]


static func _middle(ring: PackedVector2Array) -> float:
	var sum := 0.0
	for q in ring:
		sum += q.x
	return sum / ring.size()


## Does the sun reach `p` through `outline` in the hall's east wall, past the columns and the
## buildings round the court? (web/src/puzzle.ts `litThrough`, core/sunlight.py `lit_through`.)
static func lit_through(p: Vector3, sun: Vector3, h: Dictionary, outline: PackedVector2Array) -> bool:
	var o: Vector3 = h["origin"]
	var n: Vector3 = h["normal"]
	var facing := sun.dot(n)
	if facing >= -0.02 or (p - o).dot(n) < -0.01:
		return false
	var t_wall := (o - p).dot(n) / facing
	var q := p + sun * t_wall - o
	if not Geometry2D.is_point_in_polygon(Vector2(q.dot(h["u"]), q.dot(h["v"])), outline):
		return false
	for c in h["columns"]:
		if _column_blocks(p, sun, t_wall, c):
			return false
	for b in h["solids"]:
		if _solid_blocks(p, sun, t_wall, b):
			return false
	return true


## The ray still inside box `b` after leaving through the opening (the slab test).
static func _solid_blocks(p: Vector3, s: Vector3, t_wall: float, b: Array) -> bool:
	var lo := [float(b[0]) - p.x, float(b[2]) - p.y, float(b[4]) - p.z]
	var hi := [float(b[1]) - p.x, float(b[3]) - p.y, float(b[5]) - p.z]
	var d := [s.x, s.y, s.z]
	var enter := -INF
	var leave := INF
	for k in 3:
		var dk: float = d[k] if absf(d[k]) >= 1e-9 else 1e-9
		var t1: float = lo[k] / dk
		var t2: float = hi[k] / dk
		enter = maxf(enter, minf(t1, t2))
		leave = minf(leave, maxf(t1, t2))
	return leave > maxf(enter, t_wall + 0.01)


static func _column_blocks(p: Vector3, s: Vector3, t_max: float, c: Dictionary) -> bool:
	var dx := p.x - float(c["center"][0])
	var dz := p.z - float(c["center"][1])
	var a := maxf(s.x * s.x + s.z * s.z, 1e-6)
	var half_b := dx * s.x + dz * s.z
	var r := float(c["radius"])
	var disc := half_b * half_b - a * (dx * dx + dz * dz - r * r)
	if disc <= 0.0:
		return false
	var root := sqrt(disc)
	var t1 := (-half_b - root) / a
	var t2 := (-half_b + root) / a
	var enter := maxf(t1, 0.0)
	var leave := minf(t2, t_max)
	if t2 <= 1e-3 or enter >= leave:
		return false
	var y0 := p.y + s.y * enter
	var y1 := p.y + s.y * leave
	var base := 0.0 if c.get("base") == null else float(c["base"])
	return minf(y0, y1) < base + float(c["height"]) and maxf(y0, y1) > base


const KEEP_DESIGNS := 12  # the designs whose stars are kept, the latest asked for


## A design's stars, and a grid of them by centre (cells three edges wide: no star reaches a
## pixel more than three edges from its centre), so a lookup reads nine cells, not every star.
static func _stars_of(h: Dictionary, d: Dictionary) -> Dictionary:
	var key := "%s:%s:%s" % [d["tiling"], d["angle"], d["scale"]]
	var kept: Dictionary = h["stars"]
	if kept.has(key):
		var found: Dictionary = kept[key]
		kept.erase(key)  # to the end: the latest asked for
		kept[key] = found
		return found
	var stars: Array = Drafting.stars_in(h["draft"], d, h["radius"], h["at"], Vector2(h["w"], h["h"]))
	var cell := 1.0
	for s in stars:
		cell = maxf(cell, 3.0 * float(s["edge"]))
	var grid := {}
	for index in stars.size():
		var c: Vector2 = stars[index]["centre"]
		var at := Vector2i(floori(c.x / cell), floori(c.y / cell))
		if not grid.has(at):
			grid[at] = []
		grid[at].append(index)
	if kept.size() >= KEEP_DESIGNS:
		kept.erase(kept.keys()[0])
	kept[key] = {"stars": stars, "grid": grid, "cell": cell}
	return kept[key]


## Which star of `said`'s pattern holds the glass pixel: {"index", "points", "centre"}; {} in a
## tile's ground or the lead (the core's stars are drawn 0.04 of an edge inside it).
static func star_at(h: Dictionary, said: String, px: Vector2) -> Dictionary:
	var d := Drafting.parse_sentence(said)
	if d.is_empty():
		return {}
	var design := _stars_of(h, d)
	var stars: Array = design["stars"]
	var grid: Dictionary = design["grid"]
	var cell: float = design["cell"]
	var near: Array = []
	var at := Vector2i(floori(px.x / cell), floori(px.y / cell))
	for dx in [-1, 0, 1]:
		for dy in [-1, 0, 1]:
			near.append_array(grid.get(at + Vector2i(dx, dy), []))
	near.sort()  # in the pattern's order, as the core's
	for index in near:
		var s: Dictionary = stars[index]
		var e: float = s["edge"]
		if px.distance_to(s["centre"]) > 3.0 * e:  # beyond any tile's reach
			continue
		var outline: PackedVector2Array = s["outline"]
		if Geometry2D.is_point_in_polygon(px, outline) and _to_edges(outline, px) >= 0.04 * e:
			return {"index": index, "points": s["points"], "centre": s["centre"]}
	return {}


static func _to_edges(ring: PackedVector2Array, p: Vector2) -> float:
	var best := INF
	for i in ring.size():
		best = minf(best, p.distance_to(Geometry2D.get_closest_point_to_segment(p, ring[i - 1], ring[i])))
	return best


## One eight-pointed star lights the whole core, none of the ring, and is centred.
static func whole_star(n: Dictionary, core: Array, ring: Array, off: float) -> bool:
	var first: Dictionary = core[0]
	if first.is_empty() or int(first["points"]) != int(n["star_points"]):
		return false
	for c in core:
		if c.is_empty() or c["index"] != first["index"]:
			return false
	for r in ring:
		if not r.is_empty() and r["index"] == first["index"]:
			return false
	return off <= float(n["centre_tolerance"])


## Does the niche answer the windows `record` sets, at this solar hour of this day?
static func niche_answers(h: Dictionary, record: Array, day: float, hour: float) -> bool:
	return niche_answer(h, record, day, hour) != ""


## The sentence whose star answers in the niche, at this solar hour of this day; "" if none does.
static func niche_answer(h: Dictionary, record: Array, day: float, hour: float) -> String:
	if record.is_empty():
		return ""
	var sun := Space.sun_direction(hour, int(day), float(h["latitude"]))
	var n: Dictionary = h["niche"]
	var said := {}
	for s in record:  # oldest first: "east" sets them all, a window's own sentence after wins
		var r := Drafting.parse_sentence(s)
		if r.is_empty():
			continue
		if int(r["window"]) < 0:
			for k in h["strips"].size():
				said[k] = s
		else:
			said[int(r["window"])] = s
	var i := 0
	while float(n["lowest"]) + i * float(n["height_step"]) <= float(n["highest"]) + 1e-9:
		var pts := niche_points(n, float(n["lowest"]) + i * float(n["height_step"]))
		i += 1
		var traced := []
		var strip := -1
		var whole := true
		for p in pts["core"]:
			var t := through_glass(h, sun, p, said)
			if t.is_empty() or (strip >= 0 and t[0] != strip):
				whole = false
				break
			strip = t[0]
			traced.append(t)
		if not whole or not said.has(strip):
			continue
		var sentence: String = said[strip]
		var hits := []
		for t in traced:
			hits.append(star_at(h, sentence, Vector2(t[1], t[2])))
		if hits[0].is_empty():
			continue
		var ring_hits := []
		for p in pts["ring"]:
			var t := through_glass(h, sun, p, said)
			ring_hits.append({} if t.is_empty() or t[0] != strip else star_at(h, sentence, Vector2(t[1], t[2])))
		var off: float = (hits[0]["centre"] as Vector2).distance_to(Vector2(traced[0][1], traced[0][2])) / float(h["px_per_m"])
		if whole_star(n, hits, ring_hits, off):
			return sentence
	return ""


## Run every few seconds of sky time: true when the niche answers, once a day for each window's
## sentence that answers ("the same windows the same morning", the spec, is the window whose star
## is in the niche: setting others while it stays doesn't answer again).
class NicheWatch:
	var sentence := ""  # the window responsible for the latest answer
	var hall: Dictionary
	var _answered := {}  # "sentence#day" -> true, for today
	var _resonance: GDScript = load("res://resonance.gd")  # (an inner class can't see its script's statics)
	var _answer: Callable  # (hall, record, day, hour) -> String: the light test, or a test's stand-in

	func _init(h: Dictionary, answer := Callable()) -> void:
		hall = h
		_answer = answer if answer.is_valid() else _resonance.niche_answer

	func step(record: Array, day: float, hour: float) -> bool:
		var said: String = _answer.call(hall, record, day, hour)
		var today := "#%d" % int(day)
		if said == "" or _answered.has(said + today):
			return false
		for k in _answered.keys():
			if not String(k).ends_with(today):
				_answered.erase(k)
		_answered[said + today] = true
		sentence = said
		return true
