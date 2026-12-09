// The moon's disc in a sky shader (pl-2rl.3). moon.gd sets these from core/moon.py's sums:
// where the moon stands, which way its north lies, where its sun lies and how bright its
// full face is. The face is NASA's LROC map (sky/moon.png), divided by its mean so the
// markings ride on the light. Each point of it is lit by the Lommel-Seeliger law, I ~ mu0 /
// (mu0 + mu): the law for dusty, dark surfaces like the moon's, under which a full moon is
// evenly bright to its limb rather than darkened toward it as a ball of chalk would be.

uniform vec3 moon_dir = vec3(0.0, -1.0, 0.0);  // toward the moon (topocentric)
uniform vec3 moon_up = vec3(0.0, 0.0, 1.0);    // the celestial north across its disc
uniform vec3 moon_sun = vec3(0.0, 1.0, 0.0);   // from the moon toward the sun
uniform float moon_radius = 0.0045;            // radians
uniform float moon_glow = 0.0;                 // radiance of the lit face (0: no moon)
uniform float moon_earthshine = 0.0;           // the dark side, lit by the earth, against the lit
uniform float moon_sky_light = 0.0;            // its light on the clouds, against the sky's units
uniform float moon_albedo_mean = 0.5;
uniform sampler2D moon_albedo : source_color, filter_linear_mipmap, repeat_enable;

const vec3 MOON_TINT = vec3(0.86, 0.9, 1.0);

// The disc and a faint glow round it, as seen along d.
vec3 moon_sky(vec3 d) {
	if (moon_glow <= 0.0) {
		return vec3(0.0);
	}
	float c = dot(d, moon_dir);
	// The angle from the chord, not acos(c): near 1, a float's acos resolves only ~3e-4 rad,
	// a tenth of the moon's radius.
	float theta = 2.0 * asin(clamp(0.5 * length(d - moon_dir), 0.0, 1.0));
	// The haze's glow: a small ring of scattered light, strongest on a full moon.
	vec3 halo = MOON_TINT * moon_glow * 0.006 * exp(-theta / 0.012);
	float r = theta / moon_radius;
	if (r > 1.3) {
		return halo;
	}
	vec3 across = d - moon_dir * c;
	float len = length(across);
	vec3 e = len > 1e-9 ? across / len : moon_up;
	float rr = min(r, 1.0);
	// The sphere's normal where this ray meets it, facing back toward the eye.
	vec3 n = e * rr - moon_dir * sqrt(max(1.0 - rr * rr, 0.0));
	// Lunar coordinates, a right-handed frame: x toward the earth, z north (moon_up), so east
	// (Mare Crisium's side) is z cross x = moon_dir cross moon_up, the sky's west as seen.
	// Taken from the frame's handedness, not from the compass labels (see pl-5xc).
	vec3 lunar_east = normalize(cross(moon_dir, moon_up));
	float lat = asin(clamp(dot(n, moon_up), -1.0, 1.0));
	float lon = atan(dot(n, lunar_east), dot(n, -moon_dir));
	vec2 uv = vec2(0.5 + lon / (2.0 * PI), 0.5 - lat / PI);
	float albedo = texture(moon_albedo, uv).r / moon_albedo_mean;
	float mu0 = dot(n, moon_sun);
	float mu = max(dot(n, -moon_dir), 1e-3);
	// x2: a full moon's face (mu0 = mu) at 1.
	float lit = mu0 > 0.0 ? 2.0 * mu0 / (mu0 + mu) : 0.0;
	// The edge, softened over about a pixel whatever the zoom (wider, the limb's light would
	// spill past the disc on its sunward side, where mu ~ 0 and Lommel-Seeliger gives ~2).
	float aa = clamp(fwidth(r), 0.002, 0.3);
	float edge = 1.0 - smoothstep(1.0 - aa, 1.0 + aa, r);
	return halo + MOON_TINT * moon_glow * albedo * (lit + moon_earthshine) * edge;
}
