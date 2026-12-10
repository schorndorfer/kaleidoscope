// The stars (pl-gdo.3): one small quad per star of the Bright Star Catalogue, placed far off in
// its direction and drawn a few pixels across, whatever the distance. Each vertex carries the
// star's direction (VERTEX, unit, scaled by the node), its quad corner (UV, -1..1), its V
// magnitude and a seed (UV2), and its colour (COLOR, linear). stars.gd turns the node with
// the sky and keeps it on the camera.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled, shadows_disabled;

#include "res://clouds.gdshaderinc"

uniform float clouded = 0.0;        // 1 over the courts, where clouds hide them
uniform float limit_mag = 6.5;      // the faintest the eye sees on a dark night
uniform float brightness = 1.0;     // the whole sky, for the night exposure
uniform float radius_px = 1.3;      // a faint star's radius, pixels of a picture 900 high
uniform float extinction = 0.25;    // magnitudes lost per airmass (a clear, dry site)
uniform float twinkle = 1.0;        // scintillation, 0 for a still sky
uniform float saturation = 0.6;     // night vision sees little colour: 1 is the true colour

varying vec3 v_light;
varying vec2 v_corner;

void vertex() {
	vec3 dir = normalize((MODEL_MATRIX * vec4(VERTEX, 0.0)).xyz);
	float sin_alt = dir.y;
	// Airmass (Rozenberg 1966), finite at the horizon; the light lost on the way in, and the
	// twinkle, grow with it.
	float airmass = 1.0 / (max(sin_alt, 0.0) + 0.025 * exp(-11.0 * max(sin_alt, 0.0)));
	float mag = UV2.x + extinction * (airmass - 1.0);
	float seed = UV2.y;
	float amp = twinkle * min(0.08 * pow(airmass, 1.2), 0.5);
	float flicker = 1.0 + amp * (0.6 * sin(TIME * (9.0 + 5.0 * seed) + seed * 61.0)
		+ 0.4 * sin(TIME * (15.0 + 7.0 * fract(seed * 7.3)) + seed * 23.0));
	// Flux against the faintest visible star, compressed so a display can hold the sky's
	// range (Sirius is 1,500 times a sixth-magnitude star): the brightest grow a little
	// larger rather than only whiter.
	float flux = pow(10.0, -0.4 * (mag - limit_mag)) * flicker;
	float peak = 0.06 * pow(flux, 0.6);
	float radius = radius_px * (1.0 + 0.35 * clamp(log(flux) / log(10.0) - 1.5, 0.0, 2.0));
	vec3 grey = vec3(dot(COLOR.rgb, vec3(0.2126, 0.7152, 0.0722)));
	v_light = mix(grey, COLOR.rgb, saturation) * peak * brightness * step(0.0, sin_alt);
	if (clouded > 0.0 && sin_alt > 0.0) {
		vec3 eye = MODEL_MATRIX[3].xyz;
		vec2 at = eye.xz + dir.xz * ((cloud_shape.x - eye.y) / sin_alt);
		v_light *= 1.0 - clouded * cloud_density_lod(at, 0.0) * smoothstep(0.015, 0.12, sin_alt);
	}
	v_corner = UV;
	vec4 clip = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	// Sized in pixels: the corner moved in clip space, scaled back by w. More of them in a
	// larger picture, or a sharp screen and a supersampled film would lose the stars (pl-98q).
	radius *= max(VIEWPORT_SIZE.y / 900.0, 1.0);
	clip.xy += UV * (2.0 * radius / VIEWPORT_SIZE) * clip.w;
	POSITION = clip;
}

void fragment() {
	float r2 = dot(v_corner, v_corner);
	ALBEDO = v_light * exp(-3.0 * r2) * step(r2, 1.0);
}
