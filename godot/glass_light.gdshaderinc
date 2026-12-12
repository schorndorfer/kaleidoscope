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
uniform int orosi_pane = -1;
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

vec4 glass_at(int i, vec2 uv, vec2 footprint) {
#ifndef GLASS_LOD
	// Match the half-degree solar disc in blender/reference_render.py.
	// Keep the screen pixel footprint when it already covers more glass.
	if (i == orosi_pane) {
		vec2 span = max(footprint, max(abs(dFdx(uv)), abs(dFdy(uv))));
		vec2 dx = vec2(span.x, 0.0), dy = vec2(0.0, span.y);
		if (i == 0) return textureGrad(pane_glass_0, uv, dx, dy);
		if (i == 1) return textureGrad(pane_glass_1, uv, dx, dy);
		if (i == 2) return textureGrad(pane_glass_2, uv, dx, dy);
		return textureGrad(pane_glass_3, uv, dx, dy);
	}
#endif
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
		vec2 footprint = (t * radians(0.53)) / vec2(r.y - r.x, r.w - r.z);
		tint *= tint_of(glass_at(i, vec2(uv.x, 1.0 - uv.y), footprint));
	}
	if (has_drum) {
		// Toward the sun, where the ray leaves the drum's cylinder (its far crossing). The room
		// below is the square round the drum's circle, so a point on a wall or in a corner is on
		// the circle or outside it, and its ray comes in before it leaves. In the air the wall
		// and the dome must stop the light here, as the fog's coarse shadows let some by; on
		// surfaces the shadows do (and the dome's sunlit outside comes here too).
		vec2 d = P.xz - drum.xy;
		vec2 s = sun_dir.xz;
		float a = max(dot(s, s), 1e-6);
		float b = dot(d, s);
		float disc = b * b - a * (dot(d, d) - drum.z * drum.z);
		bool in_room = max(abs(d.x), abs(d.y)) < drum.z + 0.05;
#ifdef GLASS_LOD
		// The fog's box also holds the sunlit air outside the pendentives (a sphere's, about the
		// height they spring from: core/dome.py) and the drum.
		float up = P.y - (drum.w - drum.z);
		float r2 = dot(d, d);
		if (in_room && up > 0.0 && (r2 + up * up > 2.0 * drum.z * drum.z && r2 > drum.z * drum.z)) return vec3(0.0);
#endif
		if (in_room && disc > 0.0) {
			float t = (-b + sqrt(disc)) / a;
			vec3 hit = P + sun_dir * t;
			if (t > 0.0 && hit.y >= drum.w && hit.y <= drum_top) {
				float u = atan(hit.z - drum.y, hit.x - drum.x) / (2.0 * PI);
				float v = (hit.y - drum.w) / (drum_top - drum.w);
				vec4 g = GLASS_TEX(drum_glass, vec2(fract(u), 1.0 - v));
#ifdef GLASS_LOD
				tint *= g.rgb * g.a; // between the windows, wall
			} else if (hit.y > drum_top) {
				tint = vec3(0.0); // the dome
#else
				tint *= tint_of(g);
#endif
			}
		}
	}
	return tint;
}
