// A page of the Book in the hub (pl-eg7.3), lit by the shadow lamp like everything else
// (lamp_light.gdshaderinc): its texture is the manuscript page with its calligraphy, drawn
// once into a viewport (book.gd). Two-sided: a leaf shows `front` on one face and `back` on
// the other. A turning leaf bends along its length (leaf_turn, 0 to 1): it lifts from the
// left page and lays over onto the right, as a Persian book's pages turn, its free edge
// lagging so the paper curls.
shader_type spatial;
render_mode diffuse_lambert, specular_disabled, cull_disabled;

#include "res://lamp_light.gdshaderinc"

uniform sampler2D front : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D back : source_color, filter_linear_mipmap_anisotropic;
uniform bool turning = false; // a leaf (bends), or a page lying flat
uniform float leaf_turn = 0.0; // 0: lying on the left; 1: lying on the right
uniform float page_width = 0.22; // m, from the spine
uniform float rise = 0.012; // how far the open pages rise toward the spine (the book's swell)
// The reading lamp on the lectern (book.gd): its light falls on the pages untinted, so the
// calligraphy reads under the shade's coloured pattern. Computed here, not as a Godot light,
// because every hub surface's light() tints all light by the shade.
uniform vec3 reader_position = vec3(0.0);
uniform vec3 reader_color = vec3(0.0); // radiant intensity, W/sr (0: off)

varying vec3 world_pos;
varying float facing_up;

void vertex() {
	// The leaf's mesh lies flat on the left, from the spine (x = 0) to x = -page_width; z runs
	// along the spine. Each point at distance d from the spine turns about it by an angle that
	// lags toward the free edge.
	if (turning) {
		float d = clamp(-VERTEX.x / page_width, 0.0, 1.0);
		float t = leaf_turn;
		float lag = 0.35 * sin(t * PI) * d; // the free edge trails while the leaf is up
		float a = clamp(t - lag, 0.0, 1.0) * PI;
		float r = -VERTEX.x;
		VERTEX = vec3(-r * cos(a), r * sin(a) + rise * 1.2, VERTEX.z);
		NORMAL = normalize(vec3(sin(a), cos(a), 0.0));
	}
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 albedo = FRONT_FACING ? texture(front, UV).rgb : texture(back, vec2(1.0 - UV.x, UV.y)).rgb;
	ALBEDO = albedo;
	ROUGHNESS = 0.85;
	vec3 N = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 to_lamp = reader_position - world_pos;
	float d2 = max(dot(to_lamp, to_lamp), 0.01);
	float cos_in = max(dot(N, to_lamp * inversesqrt(d2)), 0.0);
	EMISSION = albedo * (night_fill(world_pos, N) + reader_color * cos_in / d2 / PI);
}

void light() {
	float n_dot_l = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * n_dot_l / PI * shade_tint(world_pos);
}
