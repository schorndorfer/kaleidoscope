# Sound for a space (pl-06t), as the web viewer's (web/src/sound.ts): the layout's sources
# (a voice at the niche, the fountain, the pools' lapping, the qanat, the birds in the beds,
# wind at the court's doors) placed in 3D, heard through the room's reverb, and footsteps
# that follow what's underfoot.
#
# Each source is two players. The direct sound is an AudioStreamPlayer3D (the camera is the
# listener), fading with distance as the web's 'inverse' panner does (unit_size = its
# reference distance). A copy, which doesn't fade, plays non-positionally into the "Room"
# bus's reverb, so walking away from a source changes it from close and clear to distant and
# roomy. Godot has no convolution reverb, so the room's impulse response isn't used; its
# reverb is set from the room's measured reverberation times (layout.acoustics) instead.
# Each room has its own (acoustics.rooms, pl-tv7.10): as you walk from one into the next,
# the reverb's size and damping glide to the new room's over about a second (a ringing dome,
# a close, wet hammam, an open court), as the web crossfades its impulse responses.
#
# The loops and footsteps are build-assets' synthesized WAVs (manifest kind "sound"), read at
# run time. M switches the sound off and on.
extends Node

const Worlds := preload("res://worlds.gd")
const KIND := {  # gain, reference distance (m), and share sent to the reverb, as the web's
	"voice": {"gain": 0.9, "ref": 2.0, "wet": 0.5 / 0.9},
	"fountain": {"gain": 0.7, "ref": 3.0, "wet": 0.15},
	"water": {"gain": 0.45, "ref": 1.5, "wet": 0.5},  # the qanat: the lapping loop
	"lapping": {"gain": 0.4, "ref": 1.5, "wet": 0.5},
	"wind": {"gain": 0.22, "ref": 2.5, "wet": 0.2},
	"birds": {"gain": 0.35, "ref": 5.0, "wet": 0.08},
	"plop": {"gain": 0.8, "ref": 2.0, "wet": 0.35},  # a pebble into the pool
}
const STRIDE := 0.75  # metres between footsteps
const STEP_GAIN := 0.35
const STEP_WET := 0.3
const JUMP := 1.5  # moved further than this in a frame: a change of view, not a walk
const EYE := 1.6
const ROOM_FADE := 0.35  # s: the time constant of the glide between rooms' reverbs

const SAMPLE_RATE := 48000
const PHRASE_SECONDS := 6.0
# The voice: a plucked phrase in the manner of Shur on G (cents above G3, start in seconds),
# the second degree a quarter tone flat, as the web's.
const PHRASE := [[0, 0.0], [150, 0.45], [300, 0.9], [500, 1.35], [300, 1.95], [150, 2.4], [0, 2.85]]
const G3 := 196.0

var plops: Array[AudioStreamWAV] = []  # a pebble into the pool, one-shots
var last_plop := -1
var layout: Dictionary
var steps := {}  # surface -> {stream, variants, seconds}
var step_dry: AudioStreamPlayer
var step_wet: AudioStreamPlayer
var step_stop := -1.0  # when the playing step's slice ends (playback seconds)
var last := Vector3.INF
var walked := 0.0
var last_variant := -1
var rng := RandomNumberGenerator.new()
var reverb: AudioEffectReverb
var reverb_now := Vector2.ZERO  # the reverb's room size and damping as heard
var reverb_goal := Vector2.ZERO  # the room's it's gliding to
var heard_room := ""


# Build the sources and footsteps for `layout`, its assets read from `assets` (the folder
# holding manifest.json). Plays at once unless `muted`.
func setup(space_layout: Dictionary, assets: String, world_id: String, muted: bool = false) -> void:
	layout = space_layout
	rng.seed = 4242
	_room_bus()
	reverb_goal = _reverb_for(layout.get("acoustics", {}))
	_set_reverb(reverb_goal)
	var loops := {}
	for a in Worlds.entries(assets, world_id):
		if a.get("kind", "") != "sound":
			continue
		var id: String = a["id"].trim_prefix("sound-")
		var stream := AudioStreamWAV.load_from_file(assets + a["path"])
		if stream == null:
			push_warning("sound: can't read " + a["path"])
			continue
		if id.begins_with("plop-"):
			plops.append(stream)
		elif id.begins_with("steps-"):
			var p: Dictionary = a.get("params", {})
			steps[id.trim_prefix("steps-")] = {
				"stream": stream, "variants": int(p.get("variants", 1)), "seconds": float(p.get("seconds_each", 0.45))
			}
		else:
			_loop(stream)
			loops[id] = stream
	for s in layout.get("sounds", []):
		var kind: String = s["kind"]
		var stream: AudioStream = _phrase() if kind == "voice" else loops.get("lapping" if kind == "water" else kind)
		if stream == null:
			continue
		var k: Dictionary = KIND.get(kind, {"gain": 0.4, "ref": 2.0, "wet": 0.3})
		# Loops start at different points, so sources of one kind aren't in unison.
		var offset := 0.0 if kind == "voice" else rng.randf() * stream.get_length()
		var dry := AudioStreamPlayer3D.new()
		dry.stream = stream
		dry.position = Vector3(s["position"][0], s["position"][1], s["position"][2])
		dry.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		dry.unit_size = k["ref"]
		dry.max_db = 0.0
		dry.volume_db = linear_to_db(k["gain"])
		dry.attenuation_filter_cutoff_hz = 20500.0  # no muffling with distance: the web has none
		add_child(dry)
		var wet := AudioStreamPlayer.new()
		wet.stream = stream
		wet.bus = "Room"
		wet.volume_db = linear_to_db(k["wet"] * k["gain"])
		add_child(wet)
		dry.play(offset)
		wet.play(offset)
	# Footsteps: at the listener (not placed), a little of them in the room.
	step_dry = AudioStreamPlayer.new()
	step_dry.volume_db = linear_to_db(STEP_GAIN)
	step_wet = AudioStreamPlayer.new()
	step_wet.bus = "Room"
	step_wet.volume_db = linear_to_db(STEP_GAIN * STEP_WET)
	add_child(step_dry)
	add_child(step_wet)
	set_muted(muted)


# A sound played once from `at` (the niche's setar, pl-0z9.4), as a voice: placed there, with a
# copy into the room's reverb; silent while the sound is off (the buses are muted).
func once(path: String, at: Vector3) -> void:
	var stream := AudioStreamWAV.load_from_file(path)
	if stream == null:
		push_warning("no sound at " + path)
		return
	var k: Dictionary = KIND["voice"]
	var dry := AudioStreamPlayer3D.new()
	dry.stream = stream
	dry.position = at
	dry.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
	dry.unit_size = k["ref"]
	dry.max_db = 0.0
	dry.volume_db = linear_to_db(k["gain"])
	dry.attenuation_filter_cutoff_hz = 20500.0
	var wet := AudioStreamPlayer.new()
	wet.stream = stream
	wet.bus = "Room"
	wet.volume_db = linear_to_db(k["wet"] * k["gain"])
	for p in [dry, wet]:
		add_child(p)
		p.finished.connect(p.queue_free)
		p.play()


# A pebble falling into the water at `at` (pl-s92.4): one of the plops, placed there, and a
# copy into the room's reverb, as a source's; each player frees itself when it's done.
func plop(at: Vector3) -> void:
	if plops.is_empty():
		return
	var v := rng.randi_range(0, plops.size() - 1)
	if v == last_plop:
		v = (v + 1) % plops.size()
	last_plop = v
	var k: Dictionary = KIND["plop"]
	var pitch := 0.92 + 0.16 * rng.randf()
	var dry := AudioStreamPlayer3D.new()
	dry.stream = plops[v]
	dry.position = at
	dry.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
	dry.unit_size = k["ref"]
	dry.max_db = 0.0
	dry.volume_db = linear_to_db(k["gain"])
	dry.attenuation_filter_cutoff_hz = 20500.0
	dry.pitch_scale = pitch
	var wet := AudioStreamPlayer.new()
	wet.stream = plops[v]
	wet.bus = "Room"
	wet.volume_db = linear_to_db(k["wet"] * k["gain"])
	wet.pitch_scale = pitch
	for p in [dry, wet]:
		add_child(p)
		p.finished.connect(p.queue_free)
		p.play()


func set_muted(on: bool) -> void:
	AudioServer.set_bus_mute(0, on)  # the Room bus sends to Master, so this silences both


func _unhandled_key_input(event: InputEvent) -> void:
	if event.pressed and not event.echo and event.keycode == KEY_M:
		set_muted(not AudioServer.is_bus_mute(0))


# A step every STRIDE walked, on whatever is underfoot at `feet` (the walker's); and the
# reverb of the room it's in.
func walk_to(feet: Vector3) -> void:
	_listen_in(room_at(feet))
	if step_stop >= 0.0 and step_dry.get_playback_position() >= step_stop:
		step_dry.stop()
		step_wet.stop()
		step_stop = -1.0
	if last == Vector3.INF:
		last = feet
		return
	var d := Vector2(feet.x - last.x, feet.z - last.z).length()
	last = feet
	if d > JUMP:
		walked = 0.0
		return
	walked += d
	if walked < STRIDE:
		return
	walked -= STRIDE
	var surface := surface_at(feet)
	if surface == "":
		return
	var file: Dictionary = steps.get(surface, steps.get("stone", {}))
	if file.is_empty():
		return
	var v := rng.randi_range(0, file["variants"] - 1)
	if v == last_variant:
		v = (v + 1) % file["variants"]  # never the same step twice running
	last_variant = v
	var pitch := 0.95 + 0.1 * rng.randf()
	for p in [step_dry, step_wet]:
		p.stream = file["stream"]
		p.pitch_scale = pitch
		p.play(v * file["seconds"])
	step_stop = (v + 1) * file["seconds"]


# What feet sound like at `feet`: a carpet (on the ground floor), else the room's floor
# ("stone", "wet"...), or "" outside every room.
func surface_at(feet: Vector3) -> String:
	var r := room_at(feet)
	if r.is_empty():
		return ""
	if absf(float(r.get("level", 0.0))) < 0.5:
		for c in layout.get("carpets", []):
			if absf(feet.x - c["center"][0]) <= c["width"] / 2.0 and absf(feet.z - c["center"][1]) <= c["length"] / 2.0:
				return "carpet"
	return r.get("footsteps", "stone")


# The room `feet` stand in (its floor below them), or {} outside every room.
func room_at(feet: Vector3) -> Dictionary:
	var p := Vector2(feet.x, feet.z)
	for r in layout["rooms"]:
		var level := float(r.get("level", 0.0))
		var rise := float(r["stair"]["rise"]) if r.has("stair") else 0.0
		if absf(feet.y - level) < 1.2 + rise and Geometry2D.is_point_in_polygon(p, _ring(r["floor"])):
			return r
	return {}


# Glide toward the reverb of `room` (the space's own outside every room).
func _listen_in(room: Dictionary) -> void:
	var id: String = room.get("id", "")
	if id == heard_room:
		return
	heard_room = id
	var acoustics: Dictionary = layout.get("acoustics", {})
	reverb_goal = _reverb_for(acoustics.get("rooms", {}).get(id, acoustics))


func _process(delta: float) -> void:
	if reverb == null or reverb_now.is_equal_approx(reverb_goal):
		return
	_set_reverb(reverb_goal + (reverb_now - reverb_goal) * exp(-delta / ROOM_FADE))


# The "Room" bus: a reverb, sent to Master, set from a room's reverberation times
# (_reverb_for).
func _room_bus() -> void:
	var at := AudioServer.get_bus_index("Room")
	if at < 0:
		AudioServer.add_bus()
		at = AudioServer.bus_count - 1
		AudioServer.set_bus_name(at, "Room")
		AudioServer.set_bus_send(at, "Master")
		AudioServer.add_bus_effect(at, AudioEffectReverb.new())
	reverb = AudioServer.get_bus_effect(at, 0)
	reverb.predelay_msec = 20.0
	reverb.dry = 0.0  # the dry sound comes from the players themselves
	reverb.wet = 1.0
	reverb.hipass = 0.05


# Godot's reverb (Freeverb) takes a room size and a damping rather than a time: the size
# follows the mid-band RT60 (500 Hz–1 kHz: ~2 s in the glass hall, ~7 s in the dome, under a
# second in the court) and the damping how much faster the highs die (4 kHz against 500 Hz).
# Returns (room size, damping).
static func _reverb_for(acoustics: Dictionary) -> Vector2:
	var rt: Array = acoustics.get("rt60_eyring_s", [])
	var mid := 1.5
	var damping := 0.5
	if rt.size() == 6:
		mid = (float(rt[2]) + float(rt[3])) / 2.0
		damping = clampf(1.0 - float(rt[5]) / float(rt[2]), 0.0, 1.0)
	return Vector2(clampf(0.35 + 0.2 * mid, 0.2, 0.95), damping)


func _set_reverb(v: Vector2) -> void:
	reverb_now = v
	reverb.room_size = v.x
	reverb.damping = v.y


static func _loop(stream: AudioStreamWAV) -> void:
	stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
	stream.loop_begin = 0
	stream.loop_end = int(round(stream.get_length() * stream.mix_rate))


# The voice's phrase, one Karplus–Strong pluck per note (a burst of noise recirculating
# through a short, damped delay line), looped every PHRASE_SECONDS; as the web's renderPhrase.
static func _phrase() -> AudioStreamWAV:
	var n_out := int(PHRASE_SECONDS * SAMPLE_RATE)
	var out := PackedFloat32Array()
	out.resize(n_out)
	var noise := 12345  # deterministic noise, so every run sounds the same
	for note in PHRASE:
		var freq: float = G3 * pow(2.0, note[0] / 1200.0)
		var n := maxi(2, int(round(SAMPLE_RATE / freq - 0.5)))  # the filter delays half a sample
		var line := PackedFloat32Array()
		line.resize(n)
		for i in range(n):
			noise = (noise * 16807) % 2147483647
			line[i] = float(noise) / 2147483647.0 * 2.0 - 1.0
		var offset := int(round(note[1] * SAMPLE_RATE))
		var i := 0
		for k in range(mini(int(1.6 * SAMPLE_RATE), n_out - offset)):
			var y := line[i]
			# The damped average of itself and its neighbour: the highs die first, as on a string.
			line[i] = 0.996 * 0.5 * (y + line[(i + 1) % n])
			out[offset + k] += 0.35 * y
			i = (i + 1) % n
	var data := PackedByteArray()
	data.resize(n_out * 2)
	for k in range(n_out):
		data.encode_s16(k * 2, int(clampf(out[k], -1.0, 1.0) * 32767.0))
	var stream := AudioStreamWAV.new()
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = SAMPLE_RATE
	stream.data = data
	_loop(stream)
	return stream


static func _ring(points: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for pt in points:
		out.append(Vector2(pt[0], pt[1]))
	return out
