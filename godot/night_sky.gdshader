// The night sky behind the stars (pl-gdo.3): black, with the Milky Way laid along the real
// galactic plane and a faint airglow at the horizon. stars.gd sets to_galactic each time the
// sky turns. The band itself is drawn, not measured: brightest and widest toward the
// galactic centre in Sagittarius, faintest toward the anticentre, broken by a little noise
// and a dark lane along its middle near the centre (the Great Rift's place, not its shape).
shader_type sky;

uniform mat3 to_galactic;          // world direction -> galactic (x: centre, z: north pole)
uniform float milky_way = 1.0;
uniform float brightness = 1.0;    // the whole sky, for the night exposure
uniform vec3 airglow = vec3(0.004, 0.005, 0.008);

float hash(vec3 p) {
	p = fract(p * 0.3183099 + 0.1);
	p *= 17.0;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float noise(vec3 x) {
	vec3 i = floor(x);
	vec3 f = fract(x);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash(i), hash(i + vec3(1, 0, 0)), f.x),
			mix(hash(i + vec3(0, 1, 0)), hash(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash(i + vec3(0, 0, 1)), hash(i + vec3(1, 0, 1)), f.x),
			mix(hash(i + vec3(0, 1, 1)), hash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void sky() {
	vec3 g = to_galactic * EYEDIR;
	float b = asin(clamp(g.z, -1.0, 1.0));
	float toward_centre = 0.5 + 0.5 * g.x / max(length(g.xy), 1e-4);  // cos l, as 0..1
	float width = radians(5.0 + 9.0 * toward_centre * toward_centre);
	float band = exp(-(b * b) / (width * width)) * (0.25 + 0.75 * pow(toward_centre, 3.0));
	float grain = 0.55 * noise(g * 9.0) + 0.3 * noise(g * 23.0) + 0.15 * noise(g * 57.0);
	band *= 0.25 + 1.2 * grain * grain;  // clumpy: star clouds and gaps
	float rift = exp(-pow((b - radians(1.0)) / radians(3.5), 2.0)) * smoothstep(0.6, 0.95, toward_centre);
	band *= 1.0 - 0.45 * rift * (0.6 + 0.8 * noise(g * 15.0));
	// Seen through more air near the horizon: the band fades out there, the airglow rises.
	float alt = max(EYEDIR.y, 0.0);
	band *= smoothstep(0.0, 0.3, alt);
	vec3 light = vec3(0.78, 0.82, 1.0) * band * 0.016 * milky_way + airglow * exp(-alt * 8.0);
	COLOR = light * brightness * step(0.0, EYEDIR.y + 0.02);
}
