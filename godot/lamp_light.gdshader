// A surface lit by the hub's shadow lamp (pl-tv7.8.1): a point light inside a glazed,
// pierced cylindrical shade. As the windows' glass does for the sun (glass_light.gdshaderinc),
// the ray from the lamp to the surface crosses the shade, and the pattern there colours the
// light, its lead lines throwing the pattern's shadows; through the shade's open top and
// bottom the light is plain. The lamp's own shadow map handles the room (the table, the
// lamp's base).
shader_type spatial;
render_mode diffuse_lambert, specular_disabled;

#include "res://lamp_light.gdshaderinc"

uniform vec4 albedo_color : source_color = vec4(0.8, 0.78, 0.74, 1.0);
// The gate: a wall inlaid with the pattern's lead lines as the shade throws them at one turn,
// `gate_turn`. Turned there, the light fills the inlaid cells and the mosaic completes; then
// `gate_open` (0 to 1) brightens the wall into the way through.
uniform bool is_gate = false;
uniform float gate_turn = 0.0;
uniform float gate_open = 0.0;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 albedo = albedo_color.rgb;
	if (is_gate) {
		// The inlay: dark lines where the shade's lead falls when it's turned to gate_turn.
		vec3 g = shade_tint_at(world_pos, gate_turn);
		float lead = 1.0 - smoothstep(0.03, 0.09, dot(g, vec3(0.299, 0.587, 0.114)));
		albedo = mix(albedo, vec3(0.08, 0.06, 0.05), lead * 0.85);
	}
	ALBEDO = albedo;
	ROUGHNESS = 0.9;
	vec3 N = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	EMISSION = albedo * night_fill(world_pos, N) + (is_gate ? vec3(1.0, 0.86, 0.62) * gate_open * gate_open * 6.0 : vec3(0.0));
}

void light() {
	float n_dot_l = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * n_dot_l / PI * shade_tint(world_pos);
}
