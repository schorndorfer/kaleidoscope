// The open sky over the courts (pl-2rl.2): the uniform sky the light model uses, brighter and
// paler toward the horizon, with the sun's disc and the glow round it. space.gd's set_sun
// gives it the same sun_dir and sky_radiance as every surface, so the disc stands where the
// sun lights from and the sky dims with the daylight ramp (by night moon.gd adds the moonlit sky, pl-df8).
// moon.gd adds the moon (moon.gdshaderinc) and its light on the clouds.
//
// Zenith radiance is sky_radiance (SKY_COLOR x 0.8 x daylight, Cycles' uniform sky), so a
// look straight up matches the reference; toward the horizon the clear sky lightens and
// whitens, as a clear desert sky does (more air along the line of sight).
shader_type sky;

#include "res://clouds.gdshaderinc"
#include "res://moon.gdshaderinc"
#include "res://milky_way.gdshaderinc"

uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);
uniform vec3 sky_radiance = vec3(0.36, 0.5, 0.8);
uniform float horizon_boost = 1.7;     // horizon radiance against the zenith's
uniform float sun_radius = 0.00465;    // radians: the sun's apparent radius, 0.2665°
uniform float limb_darkening = 0.6;    // linear law, I(mu) = 1 - u (1 - mu), u ~ 0.6 in the visible
uniform float disc_radiance = 60.0;    // against the zenith: clipped white, it blooms
uniform float aureole = 1.0;
uniform vec3 night_radiance = vec3(0.0); // the zenith's by night, as seen (moon.gd)
uniform float milky_way = 0.0;         // by night (stars.gd)

void sky() {
	vec3 d = EYEDIR;
	float lum = dot(sky_radiance, vec3(0.2126, 0.7152, 0.0722));
	// Toward the horizon: brighter, and nearer white (the sky's colour diluted by haze).
	float toward_horizon = pow(1.0 - clamp(abs(d.y), 0.0, 1.0), 4.0);
	vec3 pale = vec3(0.85, 0.9, 1.0) * lum * 1.15;
	vec3 sky = mix(sky_radiance, pale, 0.55 * toward_horizon) * mix(1.0, horizon_boost, toward_horizon);
	// Below the horizon (seen only past a court's walls, or in a reflection): the horizon's
	// light, a little darker.
	sky *= d.y < 0.0 ? mix(1.0, 0.7, clamp(-d.y * 4.0, 0.0, 1.0)) : 1.0;

	// The sun: strength as the light's (0 at the horizon, full at 8° up), redder when low.
	float elev = asin(clamp(sun_dir.y, -1.0, 1.0));
	float strength = smoothstep(0.0, radians(8.0), elev);
	vec3 tint = mix(vec3(1.0, 0.5, 0.25), vec3(1.0, 0.95, 0.88), smoothstep(0.0, radians(25.0), elev));
	// Clouds over the sun's disc dim it and its glow (pl-2rl.1).
	vec3 sd = normalize(sun_dir);
	float over_sun = sd.y > 1e-3 ? cloud_density_lod(POSITION.xz + sd.xz * ((cloud_shape.x - POSITION.y) / sd.y), 0.0) : 0.0;
	strength *= 1.0 - 0.97 * over_sun;
	float theta = acos(clamp(dot(d, sd), -1.0, 1.0));
	// The aureole: light scattered forward by haze, a tight bright core and a wide soft skirt.
	float glow = 0.9 * exp(-theta / 0.035) + 0.25 * exp(-theta / 0.25);
	sky += tint * lum * glow * aureole * strength;
	// The disc, limb-darkened, its edge softened over about a pixel.
	float r = theta / sun_radius;
	float mu = sqrt(max(1.0 - r * r, 0.0));
	float edge = 1.0 - smoothstep(0.85, 1.15, r);
	sky += tint * lum * disc_radiance * (1.0 - limb_darkening * (1.0 - mu)) * edge * strength;
	sky += night_radiance * (1.0 + 1.5 * toward_horizon);
	if (milky_way > 0.0) {
		sky += milky_way_light(d) * milky_way;
	}
	// The moon (pl-2rl.3), behind the clouds.
	sky += moon_sky(d);
	// The clouds (pl-2rl.1): the layer where the eye's ray crosses it, fading into the haze
	// toward the horizon. Bright where the sun lights their tops and edges, greyer where thick,
	// brightest near the sun (light scattered forward through them); dark at night.
	if (d.y > 0.0) {
		vec2 at = POSITION.xz + d.xz * ((cloud_shape.x - POSITION.y) / d.y);
		// Further off, a pixel covers more of the layer: read a coarser mip to keep it smooth.
		float lod = clamp(log2(1.0 / max(d.y, 0.02)) * 1.2, 0.0, 6.0);
		float c = cloud_density_lod(at, lod) * smoothstep(0.015, 0.12, d.y);
		float forward = pow(max(dot(d, sd), 0.0), 6.0);
		// Self-shading: more cloud a little way toward the sun means this side is in the
		// cloud's own shade; the edges facing the sun stay bright.
		vec2 sun_way = normalize(sd.xz + vec2(1e-4)) * 220.0;
		float ahead = cloud_density_lod(at + sun_way, lod);
		float self_shade = clamp((ahead - c) * 1.5 + c * 0.45, 0.0, 1.0);
		vec3 lit = mix(vec3(0.95, 0.96, 1.0), tint, 0.5) * lum * (1.8 + 1.5 * forward) * mix(0.55, 1.0, strength);
		vec3 shade = vec3(0.66, 0.7, 0.8) * lum * 1.15;
		vec3 cloud = mix(lit, shade, self_shade);
		// By night, the moon's light on them (moonlit tops, and brighter toward the moon).
		float toward_moon = pow(max(dot(d, moon_dir), 0.0), 6.0);
		cloud += MOON_TINT * moon_sky_light * (1.0 + 1.5 * toward_moon) * mix(1.0, 0.45, self_shade);
		sky = mix(sky, cloud, c);
	}
	COLOR = sky;
}
