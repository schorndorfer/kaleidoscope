// The open sky over the courts (pl-2rl.2): the uniform sky the light model uses, brighter and
// paler toward the horizon, with the sun's disc and the glow round it. space.gd's set_sun
// gives it the same sun_dir and sky_radiance as every surface, so the disc stands where the
// sun lights from and the sky dims with the daylight ramp (night: black, for the stars).
//
// Zenith radiance is sky_radiance (SKY_COLOR x 0.8 x daylight, Cycles' uniform sky), so a
// look straight up matches the reference; toward the horizon the clear sky lightens and
// whitens, as a clear desert sky does (more air along the line of sight).
shader_type sky;

uniform vec3 sun_dir = vec3(0.0, 1.0, 0.0);
uniform vec3 sky_radiance = vec3(0.36, 0.5, 0.8);
uniform float horizon_boost = 1.7;     // horizon radiance against the zenith's
uniform float sun_radius = 0.00465;    // radians: the sun's apparent radius, 0.2665°
uniform float limb_darkening = 0.6;    // linear law, I(mu) = 1 - u (1 - mu), u ~ 0.6 in the visible
uniform float disc_radiance = 60.0;    // against the zenith: clipped white, it blooms
uniform float aureole = 1.0;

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
	float theta = acos(clamp(dot(d, normalize(sun_dir)), -1.0, 1.0));
	// The aureole: light scattered forward by haze, a tight bright core and a wide soft skirt.
	float glow = 0.9 * exp(-theta / 0.035) + 0.25 * exp(-theta / 0.25);
	sky += tint * lum * glow * aureole * strength;
	// The disc, limb-darkened, its edge softened over about a pixel.
	float r = theta / sun_radius;
	float mu = sqrt(max(1.0 - r * r, 0.0));
	float edge = 1.0 - smoothstep(0.85, 1.15, r);
	sky += tint * lum * disc_radiance * (1.0 - limb_darkening * (1.0 - mu)) * edge * strength;
	COLOR = sky;
}
