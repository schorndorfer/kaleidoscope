// The colour the sun's light takes on its way to a point through stained glass: toward the
// sun, where the ray crosses a window's plane (or leaves the dome's drum), the glass there.
// Shared by space.gdshader (surfaces) and light_shafts.gdshader (the air). A shader without
// screen-space derivatives (fog) defines GLASS_LOD first, to sample a fixed mip level.
#ifdef GLASS_LOD
#define GLASS_TEX(s, uv) textureLod(s, uv, GLASS_LOD)
#else
#define GLASS_TEX(s, uv) texture(s, uv)
#endif

uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0); // unit, toward the sun, world space

const int MAX_PANES = 4;
uniform int pane_count = 0;
uniform vec3 pane_origin[MAX_PANES];
uniform vec3 pane_u[MAX_PANES];
uniform vec3 pane_v[MAX_PANES];
uniform vec3 pane_n[MAX_PANES]; // into the room
uniform vec4 pane_rect[MAX_PANES]; // x0, x1, y0, y1 in wall coordinates
uniform sampler2D pane_glass_0 : source_color, filter_linear_mipmap;
uniform sampler2D pane_glass_1 : source_color, filter_linear_mipmap;
uniform sampler2D pane_glass_2 : source_color, filter_linear_mipmap;
uniform sampler2D pane_glass_3 : source_color, filter_linear_mipmap;

uniform bool has_drum = false;
uniform vec4 drum = vec4(0.0); // centre x, centre z, radius, foot y
uniform float drum_top = 0.0;
uniform sampler2D drum_glass : source_color, filter_linear_mipmap, repeat_enable;

vec4 glass_at(int i, vec2 uv) {
	if (i == 0) return GLASS_TEX(pane_glass_0, uv);
	if (i == 1) return GLASS_TEX(pane_glass_1, uv);
	if (i == 2) return GLASS_TEX(pane_glass_2, uv);
	return GLASS_TEX(pane_glass_3, uv);
}

vec3 tint_of(vec4 g) {
	return g.a > 0.5 ? g.rgb : vec3(1.0);
}

// The colour the sun's light takes on its way to P through glass (white if none).
vec3 glass_tint(vec3 P) {
	vec3 tint = vec3(1.0);
	for (int i = 0; i < pane_count; i++) {
		float facing = dot(sun_dir, pane_n[i]);
		if (facing >= -0.02 || dot(P - pane_origin[i], pane_n[i]) < -0.01) continue;
		float t = dot(pane_origin[i] - P, pane_n[i]) / facing;
		vec3 q = P + sun_dir * t - pane_origin[i];
		vec4 r = pane_rect[i];
		vec2 uv = vec2((dot(q, pane_u[i]) - r.x) / (r.y - r.x), (dot(q, pane_v[i]) - r.z) / (r.w - r.z));
		if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) continue;
		tint *= tint_of(glass_at(i, vec2(uv.x, 1.0 - uv.y)));
	}
	if (has_drum) {
		// Inside the drum's cylinder (in plan), the ray toward the sun leaves it at one point.
		vec2 d = P.xz - drum.xy;
		vec2 s = sun_dir.xz;
		float a = max(dot(s, s), 1e-6);
		float b = dot(d, s);
		float c = dot(d, d) - drum.z * drum.z;
		if (c < 0.0) {
			float t = (-b + sqrt(b * b - a * c)) / a;
			vec3 hit = P + sun_dir * t;
			if (hit.y >= drum.w && hit.y <= drum_top) {
				float u = atan(hit.z - drum.y, hit.x - drum.x) / (2.0 * PI);
				float v = (hit.y - drum.w) / (drum_top - drum.w);
				tint *= tint_of(GLASS_TEX(drum_glass, vec2(fract(u), 1.0 - v)));
			}
		}
	}
	return tint;
}
