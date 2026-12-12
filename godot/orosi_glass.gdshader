// Keep the court visible through the glass, but scatter daylight in the coloured
// panes. This affects their appearance only. Floor projections use glass_light.
shader_type spatial;
render_mode cull_disabled, depth_draw_never, ambient_light_disabled, specular_disabled;

uniform sampler2D glass : source_color, filter_linear_mipmap;
uniform sampler2D behind : hint_screen_texture, filter_linear;
uniform float lamplight = 0.0;
uniform float daylight = 0.0;
global uniform float cloud_bounce;

void fragment() {
	vec4 g = texture(glass, UV);
	if (g.a < 0.5) discard;
	vec3 background = texture(behind, SCREEN_UV).rgb;
	// Dark wood and lead share the texture with the coloured glass.
	float pane = smoothstep(0.06, 0.16, max(g.r, max(g.g, g.b)));
	float scatter = FRONT_FACING ? daylight * pane : 0.0;
	// Diffuse sky reaches the pane even when the view beyond it is in shade.
	// Retain the trees' silhouettes and roll off the fill against bright sky.
	vec3 fill = 0.42 * scatter * max(vec3(1.0) - background, vec3(0.0));
	EMISSION = g.rgb * (background + fill);
	if (!FRONT_FACING) EMISSION += g.rgb * lamplight;
	ALBEDO = g.rgb * scatter;
}

void light() {
	// Backlighting only. The sun carries 5 units at full strength. Use the
	// web viewer's 0.35 scattering term, shadowed by the actual courtyard.
	if (LIGHT_IS_DIRECTIONAL) {
		float facing = clamp(-dot(NORMAL, LIGHT) * 2.5, 0.0, 1.0);
		DIFFUSE_LIGHT += LIGHT_COLOR * (0.35 / 5.0) * facing * ATTENUATION * cloud_bounce;
	}
}
