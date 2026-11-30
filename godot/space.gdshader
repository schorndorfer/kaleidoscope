// Every opaque surface of a core-exported space, lit through the stained glass.
//
// Godot's own shadow map decides whether the sun reaches a point at all (the walls, columns
// and buildings block it; the window openings are cut in the walls). This shader adds what
// Godot can't: the colour. Toward the sun from the point, where the ray crosses a window's
// plane (or leaves the dome's drum), the glass texture there tints the light, as the web
// viewer's per-pixel trace does (web/src/glassLight.ts). Glass alpha below one half is
// clear (a doorway in the panel, the gaps between arches, which the walls shadow anyway).
//
// Indirect light comes from probes baked in Blender (blender/bake_bounce.py) and is added as
// emission (Godot's ambient is off). Each bake (a moment of the day, or the sky) is one 3D
// texture: the rooms' atlas, its six directions (+x, −x, +y, −y, +z, −z) stacked in depth.
// The shader blends up to three moments and the sky by weights the CPU sets as the sun moves
// (space.gd), so moving the sun costs nothing but four numbers.
shader_type spatial;
render_mode diffuse_lambert, specular_disabled;

uniform vec4 albedo_color : source_color = vec4(1.0);
uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool use_texture = false;
uniform bool use_vertex_color = false;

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

// Baked indirect light: probes in an atlas, one texture per direction.
uniform bool has_probes = false;
uniform float probe_scale = 1.0; // the bake (E/π) to radiance on a white surface
uniform float probe_spacing = 0.75;
uniform vec3 probe_atlas = vec3(1.0); // cells along x, y, z
const int MAX_ROOMS = 8;
uniform int room_count = 0;
uniform vec4 room_zone[MAX_ROOMS]; // x0, x1, z0, z1 in plan
uniform vec2 room_height[MAX_ROOMS]; // floor, top
uniform vec3 room_origin[MAX_ROOMS];
uniform vec3 room_size[MAX_ROOMS];
uniform vec3 room_offset[MAX_ROOMS];
uniform sampler3D probe_0 : filter_linear; // the three nearest moments, then the sky
uniform sampler3D probe_1 : filter_linear;
uniform sampler3D probe_2 : filter_linear;
uniform sampler3D probe_3 : filter_linear;
uniform vec4 probe_weight = vec4(0.0); // each one's share: the moments' times the sun's strength, the sky's by daylight
// Outdoors (outside every baked room): the open sky's light, scaled by how much sky a
// surface faces (its shading by buildings is left out).
uniform vec3 sky_radiance = vec3(0.0);

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec4 glass_at(int i, vec2 uv) {
	if (i == 0) return texture(pane_glass_0, uv);
	if (i == 1) return texture(pane_glass_1, uv);
	if (i == 2) return texture(pane_glass_2, uv);
	return texture(pane_glass_3, uv);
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
				tint *= tint_of(texture(drum_glass, vec2(fract(u), 1.0 - v)));
			}
		}
	}
	return tint;
}

// Direction d's light at atlas coordinate `cell` (in cells), blended over the bakes.
vec3 probe(int d, vec3 cell) {
	// Direction d's atlas is the d-th block of the texture's depth.
	vec3 uvw = vec3(cell.xy / probe_atlas.xy, (float(d) * probe_atlas.z + cell.z) / (6.0 * probe_atlas.z));
	vec3 sum = vec3(0.0);
	if (probe_weight.x > 0.0) sum += probe_weight.x * texture(probe_0, uvw).rgb;
	if (probe_weight.y > 0.0) sum += probe_weight.y * texture(probe_1, uvw).rgb;
	if (probe_weight.z > 0.0) sum += probe_weight.z * texture(probe_2, uvw).rgb;
	if (probe_weight.w > 0.0) sum += probe_weight.w * texture(probe_3, uvw).rgb;
	return sum;
}

// Baked indirect light at P facing N (zero outside every baked room).
vec3 indirect(vec3 P, vec3 N) {
	if (!has_probes) return sky_radiance * (0.5 + 0.5 * N.y);
	for (int i = 0; i < room_count; i++) {
		vec4 z = room_zone[i];
		vec2 h = room_height[i];
		if (P.x < z.x || P.x > z.y || P.z < z.z || P.z > z.w || P.y < h.x - 0.05 || P.y > h.y) continue;
		vec3 q = P + N * probe_spacing * 0.5;
		vec3 cell = clamp((q - room_origin[i]) / probe_spacing, vec3(0.0), room_size[i] - 1.0);
		vec3 at = room_offset[i] + cell + 0.5; // cell centre i sits at (i + 0.5) / n
		vec3 n2 = N * N;
		vec3 x = N.x > 0.0 ? probe(0, at) : probe(1, at);
		vec3 y = N.y > 0.0 ? probe(2, at) : probe(3, at);
		vec3 zz = N.z > 0.0 ? probe(4, at) : probe(5, at);
		return (x * n2.x + y * n2.y + zz * n2.z) * probe_scale;
	}
	return sky_radiance * (0.5 + 0.5 * N.y);
}

void fragment() {
	vec4 a = albedo_color;
	if (use_texture) a *= texture(albedo_texture, UV);
	if (use_vertex_color) a *= COLOR;
	ALBEDO = a.rgb;
	ROUGHNESS = 0.9;
	vec3 N = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	EMISSION = a.rgb * indirect(world_pos, N);
}

void light() {
	// Lambert, as Godot's own: LIGHT_COLOR carries energy times PI.
	float n_dot_l = max(dot(NORMAL, LIGHT), 0.0);
	DIFFUSE_LIGHT += LIGHT_COLOR * ATTENUATION * n_dot_l / PI * glass_tint(world_pos);
}
