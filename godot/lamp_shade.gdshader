// The shade itself, seen from the room: its glass glowing with the lamp behind it.
shader_type spatial;
render_mode unshaded, cull_disabled;

uniform sampler2D shade_glass : source_color, filter_linear_mipmap, repeat_enable;
uniform float glow = 2.5;
uniform float shade_turn = 0.0;

void fragment() {
	vec2 uv = vec2(fract(UV.x + shade_turn / (2.0 * PI)), UV.y);
	ALBEDO = texture(shade_glass, uv).rgb * glow;
}
