# The first resonance's moment (pl-0z9.4), as the web's moment.ts: when the niche answers,
# about half a minute of the hall replying. The light swells (world.gd: a cloud drifting off
# the sun, or the clear sun a little stronger), a setar phrase sounds from the niche, and a
# couplet of Hafez is written, word by word as a reed pen would, with Gertrude Bell's English
# fading in beneath; it holds, then everything fades. Driven by the scene's clock (update),
# so a fixed frame rate sees the same moment every time.
extends CanvasLayer

const TIMING := {
	"swell": 4.0,  # s: the light rising
	"setar": 3.0,  # s: when the setar starts
	"write": 6.0,  # s: when the pen starts
	"word": 0.5,  # s: a word's wipe, at a reed pen's pace
	"pause": 0.7,  # s: between the half-lines
	"ink": 1.0,  # s: a word's ink darkening after its wipe, from 85 %
	"english": 2.0,  # s: Bell's English fading in, once the Persian is written
	"hold": 10.0,  # s: all of it held
	"fade": 4.0,  # s: and everything fading out
}
const SOFT := 0.3  # of a word's width: the wipe's soft edge
const INK := Color("#f6ead0")
# Nastaʿlīq words fall from right to left: the wipe runs leftward and a little down, as the
# web's 250° gradient. (In a canvas item's vertex shader VERTEX is the label's own space.)
const WIPE := """
shader_type canvas_item;
uniform float wipe = 0.0;
uniform vec2 size = vec2(100.0, 50.0);
uniform float soft = 0.3;
varying vec2 local;
void vertex() { local = VERTEX; }
void fragment() {
	float p = ((size.x - local.x) / size.x + 0.36 * local.y / size.y) / 1.36;
	float x = -soft + wipe * (1.0 + soft);
	COLOR.a *= 1.0 - smoothstep(x, x + soft, p);
}
"""

var setar: Callable  # plays the phrase from the niche
var _start := -1.0
var _words: Array = []  # {label, at}
var _english: VBoxContainer
var _written := 0.0  # s after the start: the last word's wipe done
var _sounded := false
var _box: Control
var _shade: TextureRect
var _font := FontFile.new()
var _latin := SystemFont.new()
var _wipe := Shader.new()
var _scale := 1.0


func _init() -> void:
	layer = 5
	_font.load_dynamic_font(ProjectSettings.globalize_path("res://fonts/NotoNastaliqUrdu-Regular.ttf"))
	_latin.font_names = PackedStringArray(["Georgia", "Times New Roman", "serif"])
	_latin.font_italic = true
	_wipe.code = WIPE


var playing: bool:
	get:
		return _start >= 0.0


## Begin at `now` (seconds), writing `couplet`: {persian: [two half-lines], english: [lines]}.
func begin(now: float, couplet: Dictionary) -> void:
	_clear()
	_start = now
	_sounded = false
	_words = []
	_scale = get_viewport().get_visible_rect().size.y / 720.0  # the web's sizes, at 720 high
	_shade = TextureRect.new()  # a soft dark ground under the words, deeper than the web's
	# (owner, 11 Dec 2026): from the niche the English falls across the lit star's glass
	var g := GradientTexture2D.new()
	g.fill = GradientTexture2D.FILL_RADIAL
	g.fill_from = Vector2(0.5, 0.5)
	g.fill_to = Vector2(0.5, 0.0)
	g.gradient = Gradient.new()
	g.gradient.offsets = PackedFloat32Array([0.0, 0.6, 1.0])
	g.gradient.colors = PackedColorArray([Color(0.04, 0.03, 0.016, 0.75), Color(0.04, 0.03, 0.016, 0.5), Color(0.04, 0.03, 0.016, 0.0)])
	_shade.texture = g
	_shade.stretch_mode = TextureRect.STRETCH_SCALE
	_shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	add_child(_shade)
	_box = VBoxContainer.new()
	_box.alignment = BoxContainer.ALIGNMENT_END
	_box.add_theme_constant_override("separation", int(4 * _scale))
	add_child(_box)
	var at: float = TIMING["write"]
	var halves: Array = couplet.get("persian", ["", ""])
	for i in halves.size():
		if i > 0:
			at += TIMING["pause"]
		var line := HBoxContainer.new()
		line.layout_direction = Control.LAYOUT_DIRECTION_RTL  # the first word at the right
		line.alignment = BoxContainer.ALIGNMENT_CENTER
		line.add_theme_constant_override("separation", int(9 * _scale))
		_box.add_child(line)
		for w in String(halves[i]).split(" ", false):
			var label := Label.new()
			label.text = w
			label.add_theme_font_override("font", _font)
			label.add_theme_font_size_override("font_size", int(30 * _scale))
			label.add_theme_color_override("font_color", INK)
			label.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.75))
			label.add_theme_constant_override("shadow_outline_size", int(10 * _scale))
			label.add_theme_constant_override("shadow_offset_x", 0)
			label.add_theme_constant_override("shadow_offset_y", 0)
			var m := ShaderMaterial.new()
			m.shader = _wipe
			m.set_shader_parameter("soft", SOFT)
			label.material = m
			line.add_child(label)
			_words.append({"label": label, "at": at})
			at += TIMING["word"]
	_written = at
	_english = VBoxContainer.new()
	_english.add_theme_constant_override("separation", 0)
	for text in couplet.get("english", []):
		var p := Label.new()
		p.text = text
		p.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		p.add_theme_font_override("font", _latin)
		p.add_theme_font_size_override("font_size", int(15 * _scale))
		p.add_theme_color_override("font_color", Color(INK, 0.88))
		p.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.9))
		p.add_theme_constant_override("shadow_outline_size", int(8 * _scale))
		p.add_theme_constant_override("shadow_offset_x", 0)
		p.add_theme_constant_override("shadow_offset_y", 0)
		_english.add_child(p)
	_box.add_child(_english)
	update(now)


## The moment at `now`: draws the couplet, and returns how far the light has swelled (0 to 1,
## eased), 0 once it's over.
func update(now: float) -> float:
	if not playing:
		return 0.0
	var t := now - _start
	var fade_at: float = _written + TIMING["english"] + TIMING["hold"]
	if t >= fade_at + TIMING["fade"]:
		_start = -1.0
		_clear()
		return 0.0
	if not _sounded and t >= TIMING["setar"]:
		_sounded = true
		if setar.is_valid():
			setar.call()
	_place()
	for w in _words:
		var label: Label = w["label"]
		var m := label.material as ShaderMaterial
		m.set_shader_parameter("wipe", _clamp01((t - w["at"]) / TIMING["word"]))
		m.set_shader_parameter("size", label.size)
		label.modulate.a = 0.85 + 0.15 * _clamp01((t - w["at"] - TIMING["word"]) / TIMING["ink"])
	_english.modulate.a = _ease(_clamp01((t - _written) / TIMING["english"]))
	var out := 1.0 - _ease(_clamp01((t - fade_at) / TIMING["fade"]))
	_box.modulate.a = out
	_shade.modulate.a = out
	return _ease(_clamp01(t / TIMING["swell"])) * out


# Centred, its foot 7 % above the bottom, at most 760 px wide (scaled), as the web's #couplet.
func _place() -> void:
	var view := get_viewport().get_visible_rect().size
	var width := minf(760.0 * _scale, view.x - 32.0 * _scale)
	var need := _box.get_combined_minimum_size()
	_box.size = Vector2(width, need.y)
	_box.position = Vector2((view.x - width) / 2.0, view.y * 0.93 - need.y)
	var pad := Vector2(28.0, 20.0) * _scale
	_shade.position = _box.position - pad
	_shade.size = _box.size + 2.0 * pad


func _clear() -> void:
	for c in get_children():
		c.queue_free()
	_words = []


static func _clamp01(v: float) -> float:
	return clampf(v, 0.0, 1.0)


static func _ease(s: float) -> float:
	return s * s * (3.0 - 2.0 * s)
