// Stained glass, lit by what's behind it: the screen behind each pixel (everything opaque,
// already drawn: the sky, the court, the buildings in sun or shade) seen through the glass's
// colour. That's how the path tracer treats it too (transmitted = colour × the light behind),
// so a pane is bright against the sky, dark against a building in shade, and coloured by
// whatever stands behind it, with no model of the outside needed. Where the texture is clear
// (between the arches, a doorway in the panel), nothing is drawn.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;

uniform sampler2D glass : source_color, filter_linear_mipmap;
uniform float lamplight = 0.0; // by night, seen from outside: the light of the room within
uniform sampler2D behind : hint_screen_texture, filter_linear;

void fragment() {
	vec4 g = texture(glass, UV);
	if (g.a < 0.5) discard;
	ALBEDO = g.rgb * texture(behind, SCREEN_UV).rgb;
	if (!FRONT_FACING) ALBEDO += g.rgb * lamplight;
}
