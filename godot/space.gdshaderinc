// Every opaque surface of a core-exported space, lit through the stained glass: the body of
// space.gdshader (one-sided, the default) and space_two_sided.gdshader (a glTF material marked
// double-sided, as the dome's shell is: seen from outside, its back faces are its exterior).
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

uniform vec4 albedo_color : source_color = vec4(1.0);
uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform bool alpha_cut = false; // a glTF MASK material (a carpet's fringe): cut where alpha < 0.5
uniform bool use_texture = false;
uniform bool use_vertex_color = false;
uniform float roughness = 0.9; // matte, but water and polished floors (space.gd) reflect
// The water's mirror (water.gd): a camera reflected under the water plane renders the scene
// into mirror_tex; the water shows it where it lies on that plane, projecting each point
// through mirror_vp. While that camera draws (its cull mask carries MIRROR_LAYER), everything
// at or below the plane is cut away, as if the water were a window onto the reflected world.
uniform bool is_water = false;
uniform float mirror_clip = -1.0e6; // the mirrored plane's height (world y)
uniform sampler2D mirror_tex : filter_linear, repeat_disable;
uniform mat4 mirror_vp;
const uint MIRROR_LAYER = 1u << 19u;
// Ripples (pl-s92.2), as the web's (web/src/ripples.ts): a breeze, and up to eight rings
// (x, z, start time on water_time's clock) spreading from where something fell in.
uniform vec3 ripples[8];
uniform float water_time = 0.0;

// What lies under the water (pl-s92.5), as the web's (web/src/poolFloor.ts): the eye's ray,
// bent into the water through its (rippled) surface, met by the pool's tiled floor or sides,
// and tinted by the water it went through (red fading first), there and back for the light.
uniform bool has_pool = false;
uniform vec4 pool_box; // the water's x0, z0, x1, z1
uniform float pool_floor; // its floor's height (world y)
uniform sampler2D pool_tiles : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

vec3 underwater(vec3 P, vec3 look, vec3 Nw) {
	vec3 r = refract(look, Nw, 1.0 / 1.33);
	r.y = min(r.y, -1e-3);
	r = normalize(r);
	float tf = (pool_floor - P.y) / r.y;
	float tx = abs(r.x) < 1e-5 ? 1e9 : ((r.x > 0.0 ? pool_box.z : pool_box.x) - P.x) / r.x;
	float tz = abs(r.z) < 1e-5 ? 1e9 : ((r.z > 0.0 ? pool_box.w : pool_box.y) - P.z) / r.z;
	float t = max(min(tf, min(tx, tz)), 0.0);
	vec3 H = P + r * t;
	vec3 tiles;
	if (t >= tf - 1e-4) tiles = texture(pool_tiles, H.xz).rgb;
	else if (tx < tz) tiles = 0.8 * texture(pool_tiles, vec2(H.z, H.y)).rgb; // the sides, in shade
	else tiles = 0.8 * texture(pool_tiles, vec2(H.x, H.y)).rgb;
	vec3 transmit = exp(-vec3(0.9, 0.3, 0.22) * (t + P.y - H.y));
	return tiles * transmit + vec3(0.01, 0.05, 0.06) * (1.0 - transmit);
}

// The water's slope (dh/dx, dh/dz) at p (world x, z) at time t.
vec2 water_slope(vec2 p, float t) {
	float a = p.x * 2.3 + p.y * 0.7 + t * 1.1;
	float b = p.y * 3.7 - t * 1.6;
	vec2 g = vec2(cos(a) * 2.3, cos(a) * 0.7 + cos(b) * 3.7) * 0.004;
	for (int i = 0; i < 8; i++) {
		float age = t - ripples[i].z;
		if (age < 0.0 || age > 8.0) continue;
		vec2 d = p - ripples[i].xy;
		float r = length(d) + 1e-4;
		float x = r - age * 0.45; // RING_SPEED
		float w = 0.08 + 0.06 * age;
		float envelope = exp(-x * x / (w * w)) * exp(-0.5 * age) / sqrt(1.0 + 4.0 * r);
		g += d / r * envelope * cos(x * TAU / 0.14) * 0.35; // RING_WAVELENGTH
	}
	return g;
}
// Grime where light reaches least (the baked light is low: corners, the backs of niches,
// under vaults) and a faint band along the foot of a wall.
uniform float grime = 0.18; // the most it darkens a surface

#include "res://glass_light.gdshaderinc"
#include "res://clouds.gdshaderinc"
#include "res://lantern_light.gdshaderinc"


// Baked indirect light: probes in an atlas, one texture per direction.
uniform bool has_probes = false;
uniform float probe_scale = 1.0; // the bake (E/π) to radiance on a white surface
uniform float probe_spacing = 0.75;
uniform vec3 probe_atlas = vec3(1.0); // cells along x, y, z
const int MAX_ROOMS = 12;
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
// surface faces (its shading by buildings is left out). No light from the ground: a tree's
// crown sees its own shaded lawn below, and Cycles keeps its underside dark (pl-9oz).
uniform vec3 sky_radiance = vec3(0.0);

vec3 sky(vec3 N) {
	return sky_radiance * (0.5 + 0.5 * N.y);
}

// The rooms' lamps after dark (lamps.gd): their colour (black by day), the light they bounce
// about each room they hang in (x0, x1, z0, z1), and a lamp's own bowl, glowing.
uniform vec3 lamplight = vec3(0.0);
uniform float lamp_fill = 0.0;
const int MAX_LAMP_ROOMS = 6; // the hall, the dome chamber, the vestibule and the baths' two halls
uniform int lamp_rooms = 0;
uniform vec4 lamp_zone[MAX_LAMP_ROOMS];
uniform float lamp_bowl = 0.0;

varying vec3 world_pos;

// Walls whose arches are set back (the court's arcades, pl-psu.20), lit as if they were, as
// the web viewer does (web/src/layout.ts recessedWall): the mask (white inside an opening),
// the texture with its recesses unpainted, the depth, and the metres the texture repeats.
// Wool pile leans one way (here +z, along every carpet's length), so a carpet looks lighter
// seen with the pile, where the eye catches the fibres' sides, and darker against it; most
// at a slant, not at all from straight above (pl-7bw). As the web viewer's pileSheen.
uniform float pile_sheen = 0.0;
uniform float glaze = 0.0; // glazed tile: the sun's glint on it (space.gd), 0 for none
uniform vec2 pile_dir = vec2(0.0, 1.0); // in plan (x, z)

uniform bool recess_on = false;
uniform sampler2D recess_mask : filter_linear_mipmap, repeat_enable;
uniform sampler2D recess_albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float recess_depth = 0.4;
uniform vec2 recess_period = vec2(3.6, 7.0);
varying float recess_sun; // how much of the sun reaches this point of a recess (fragment to light)

uniform float wind = 1.0; // 0 still air … 1 a light breeze (leaves move a few centimetres)

// Where the wind has moved a vertex that sways (its colour's alpha below one: 1 − alpha is
// how freely, set by the core, persia/trees.py with_sway): a slow sway with gusts, the same
// across a tree but out of step from tree to tree, and a quick flutter that differs leaf by
// leaf. Driven by TIME, which a tour's --fixed-fps steps exactly, so films reproduce.
vec3 swayed(vec3 p, float w, float t) {
	float phase = dot(p.xz, vec2(0.31, 0.23));
	float gust = 0.55 + 0.45 * sin(t * 0.37 + p.x * 0.07 + p.z * 0.05);
	vec3 sway = vec3(sin(t * 1.1 + phase), 0.0, 0.6 * sin(t * 1.43 + 1.3 * phase)) * gust;
	float flutter = sin(t * 6.3 + dot(p, vec3(13.1, 17.7, 11.3)));
	return p + w * wind * (0.045 * sway + vec3(0.008, 0.012, 0.008) * flutter);
}

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
#ifdef SWAYS // space_swaying.gdshader
	float w = 1.0 - COLOR.a;
	if (use_vertex_color && w > 0.004) {
		world_pos = swayed(world_pos, w, TIME);
		VERTEX = (inverse(MODEL_MATRIX) * vec4(world_pos, 1.0)).xyz;
	}
#endif
}

// Direction d's light at atlas coordinate `cell` (in cells), blended over the bakes.
vec3 probe(int d, vec3 cell) {
	// Direction d's atlas is the d-th block of the texture's depth.
	vec3 uvw = vec3(cell.xy / probe_atlas.xy, (float(d) * probe_atlas.z + cell.z) / (6.0 * probe_atlas.z));
	vec3 sum = vec3(0.0);
	if (probe_weight.x > 0.0) sum += probe_weight.x * texture(probe_0, uvw).rgb;
	if (probe_weight.y > 0.0) sum += probe_weight.y * texture(probe_1, uvw).rgb;
	if (probe_weight.z > 0.0) sum += probe_weight.z * texture(probe_2, uvw).rgb;
	// The sun's bounce dims as clouds cover the sun (its share where you stand: the bake's
	// light came in from all round, so one value, not traced per point); the sky's doesn't.
	sum *= cloud_bounce;
	if (probe_weight.w > 0.0) sum += probe_weight.w * texture(probe_3, uvw).rgb;
	return sum;
}

// The floor height of the baked room holding P (or 0 outside them).
float room_floor(vec3 P) {
	for (int i = 0; i < room_count; i++) {
		vec4 z = room_zone[i];
		vec2 h = room_height[i];
		if (P.x >= z.x && P.x <= z.y && P.z >= z.z && P.z <= z.w && P.y >= h.x - 0.05 && P.y <= h.y) return h.x;
	}
	return 0.0;
}

// The baked room holding P, or -1.
int room_of(vec3 P) {
	for (int i = 0; i < room_count; i++) {
		vec4 z = room_zone[i];
		vec2 h = room_height[i];
		if (P.x >= z.x && P.x <= z.y && P.z >= z.z && P.z <= z.w && P.y >= h.x - 0.05 && P.y <= h.y) return i;
	}
	return -1;
}

// Baked indirect light at P facing N (zero outside every baked room).
vec3 indirect(vec3 P, vec3 N) {
	if (!has_probes) return sky(N);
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
	return sky(N);
}

void fragment() {
	if ((CAMERA_VISIBLE_LAYERS & MIRROR_LAYER) != 0u && world_pos.y < mirror_clip + 0.005) {
		discard;
	}
	vec4 a = albedo_color;
	if (use_texture) a *= texture(albedo_texture, UV);
	// Vertex colours (columns, muqarnas, trees): glTF's are linear and Godot's importer keeps
	// them so (its mesh arrays hold the file's bytes), so they're used as they are. Decoding
	// them again from sRGB, as this once did, drew dark colours near black: the trees' leaves
	// at a fifth of Cycles' or less (pl-9oz).
	if (use_vertex_color) {
		a.rgb *= COLOR.rgb;
	}
	ALBEDO = a.rgb;
	ALPHA = alpha_cut ? a.a : 1.0;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	ROUGHNESS = roughness;
	vec3 N = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 V = normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.0)).xyz);
	// A recess: no geometry, so ask what's really there. In the wall's frame (along u, up,
	// out n) the eye's ray carried back the recess depth lands on the back wall if it's still
	// inside the opening (an arch is convex), else it met a side wall; a point is in sun where
	// its ray toward the sun, carried forward to the face, lands inside the opening (a side
	// wall taken at half depth). UV is metres over the period, v running down the image.
	if (pile_sheen > 0.0) {
		vec3 D = -V; // eye to the carpet
		float along = dot(normalize(D.xz), pile_dir); // -1 against ... 1 with
		float s = along * (1.0 - abs(D.y)); // fades looking straight down
		a.rgb *= 1.0 + pile_sheen * s;
		ALBEDO = a.rgb;
	}
	recess_sun = 1.0;
	float recess_sky = 1.0;
	if (recess_on && texture(recess_mask, UV).r > 0.5) {
		vec3 up = vec3(0.0, 1.0, 0.0);
		vec3 u = normalize(cross(up, N));
		vec2 to_uv = vec2(1.0, -1.0) / recess_period;
		vec2 along = vec2(-dot(V, u), -dot(V, up)) / max(dot(V, N), 0.05); // per metre deep
		vec2 back = UV + along * recess_depth * to_uv;
		bool sees_back = texture(recess_mask, back).r > 0.5;
		float depth = sees_back ? recess_depth : 0.5 * recess_depth;
		vec2 at = UV + along * depth * to_uv;
		float facing = dot(sun_dir, N);
		vec2 to_sun = vec2(dot(sun_dir, u), dot(sun_dir, up)) / max(facing, 0.05);
		recess_sun = facing > 0.0 ? texture(recess_mask, at + to_sun * depth * to_uv).r : 0.0;
		a.rgb = albedo_color.rgb * texture(recess_albedo, sees_back ? back : UV).rgb;
		ALBEDO = a.rgb;
		recess_sky = sees_back ? 0.5 : 0.7; // a recess sees less of the sky
	}
	// A two-sided shell seen from outside its room (the dome from the court) shows its back
	// face, which takes the open sky's light, not the probes baked inside the room it closes
	// (Godot has already turned NORMAL to face the eye). A back face seen from inside the
	// same room (an open arch's far side in the hall) is lit by the room, as any surface is.
	bool outside = false;
#ifdef TWO_SIDED
	if (!FRONT_FACING) {
		int r = room_of(world_pos);
		outside = r < 0 || r != room_of(CAMERA_POSITION_WORLD);
	}
#endif
	vec3 bounce = (outside ? sky(N) : indirect(world_pos, N)) * recess_sky;
	for (int i = 0; i < lamp_rooms && !outside; i++) {
		vec2 inside = step(lamp_zone[i].xz, world_pos.xz) * step(world_pos.xz, lamp_zone[i].yw);
		bounce += lamplight * lamp_fill * inside.x * inside.y * recess_sky;
	}
	if (has_probes && !outside) {
		// Dim where the baked light is dim (its brightness against a well-lit room's), and
		// a little at the foot of walls, where feet and damp reach.
		float lit = dot(bounce, vec3(0.2126, 0.7152, 0.0722));
		float dark = 1.0 - smoothstep(0.004, 0.03, lit);
		float foot = (1.0 - smoothstep(0.0, 0.35, world_pos.y - room_floor(world_pos))) * step(abs(N.y), 0.5);
		a.rgb *= 1.0 - grime * clamp(dark + 0.6 * foot, 0.0, 1.0);
		ALBEDO = a.rgb;
	}
	// Every surface also reflects a little of the room's light, most at grazing angles (Schlick's
	// Fresnel, damped by roughness as in Lazarov's approximation): the probes' light from the
	// mirror direction. Without it rough dark surfaces read far too dark against Cycles (a carpet
	// seen across the floor reflects about as much as it scatters). Glossy surfaces (water,
	// polished floors) take their reflections from SSR instead, so it fades out on them.
	vec3 R = reflect(-V, N);
	float f0 = 0.04;
	float grazing = pow(1.0 - clamp(dot(N, V), 0.0, 1.0), 5.0);
	float fresnel = f0 + (max(1.0 - roughness, f0) - f0) * grazing;
	float rough = smoothstep(0.3, 0.6, roughness);
	vec3 sheen = (outside ? sky(R) : indirect(world_pos, R)) * fresnel * rough;
	EMISSION = a.rgb * bounce * (1.0 - fresnel * rough) + sheen;
	if (lamp_bowl > 0.0) { // brightest where you look through to the flame, amber at the edges
		float heart = pow(clamp(dot(N, V), 0.0, 1.0), 2.5);
		EMISSION += a.rgb * lamplight * lamp_bowl * mix(vec3(0.16, 0.1, 0.05), vec3(1.0), heart);
	}
	if (is_water && abs(world_pos.y - mirror_clip) < 0.02) {
		// The mirror: Schlick's Fresnel for water (f0 0.02), what it doesn't reflect lit as
		// before. Rough to SSR, which the mirror replaces.
		// The ripples tilt the surface: it looks elsewhere in the mirror, and its Fresnel turns.
		vec2 g = water_slope(world_pos.xz, water_time);
		vec3 Nw = normalize(vec3(-g.x, 1.0, -g.y));
		vec4 c = mirror_vp * vec4(world_pos, 1.0);
		vec2 uv = vec2(0.5 + 0.5 * c.x / c.w, 0.5 - 0.5 * c.y / c.w) + g * vec2(0.25, -0.25);
		float F = 0.02 + 0.98 * pow(1.0 - clamp(dot(Nw, V), 0.0, 1.0), 5.0);
		ROUGHNESS = 1.0;
		vec3 under = has_pool ? underwater(world_pos, -V, Nw) : a.rgb;
		ALBEDO = under * (1.0 - F);
		EMISSION = under * bounce * (1.0 - F) + F * texture(mirror_tex, uv).rgb;
	}
}

void light() {
	// Lambert, as Godot's own: LIGHT_COLOR carries energy times PI.
	float n_dot_l = max(dot(NORMAL, LIGHT), 0.0);
	// Clouds (pl-2rl.1): the sun's share where this point's ray toward it crosses their layer,
	// through the glass or not, so a passing cloud dims the coloured patches too.
	vec3 sun = LIGHT_COLOR * ATTENUATION;
	if (LIGHT_IS_DIRECTIONAL) { // not a lamp in the room (lamps.gd): through no glass, under no cloud
		sun *= glass_tint(world_pos) * recess_sun * cloud_sun(world_pos, sun_dir);
	} else if (lantern_on > 0.5) {
		// The drafting table's lantern (lantern.gd) is the omni light whose direction here is
		// the flame's: the hall's oil lamps hang elsewhere. Its glass colours its light.
		vec3 to_light = normalize((INV_VIEW_MATRIX * vec4(LIGHT, 0.0)).xyz);
		if (dot(to_light, normalize(lantern_flame - world_pos)) > 0.9999) {
			sun *= lantern_tint(world_pos);
		}
	}
	DIFFUSE_LIGHT += sun * n_dot_l / PI;
	if (glaze > 0.0) {
		// A glaze's glint: Blinn-Phong about the half vector, normalised so a broad sheen and
		// a tight one carry the same light; Schlick's Fresnel brightens it toward grazing.
		vec3 H = normalize(LIGHT + VIEW);
		float shine = 48.0;
		float n_dot_h = max(dot(NORMAL, H), 0.0);
		float fres = 0.04 + 0.96 * pow(1.0 - max(dot(VIEW, H), 0.0), 5.0);
		SPECULAR_LIGHT += sun * glaze * fres * (shine + 8.0) / (8.0 * PI) * pow(n_dot_h, shine) * n_dot_l;
	}
}
