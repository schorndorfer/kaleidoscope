// The Milky Way in a sky shader, laid along the real galactic plane (pl-gdo.3). stars.gd sets
// to_galactic each time the sky turns. The band itself is drawn, not measured: brightest and
// widest toward the galactic centre in Sagittarius, faintest toward the anticentre, broken by a
// little noise and a dark lane along its middle near the centre (the Great Rift's place, not
// its shape).
uniform mat3 to_galactic;          // world direction -> galactic (x: centre, z: north pole)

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

// Its light along d, fading out toward the horizon, where it's seen through more air.
vec3 milky_way_light(vec3 d) {
	vec3 g = to_galactic * d;
	float b = asin(clamp(g.z, -1.0, 1.0));
	float toward_centre = 0.5 + 0.5 * g.x / max(length(g.xy), 1e-4);  // cos l, as 0..1
	float width = radians(5.0 + 9.0 * toward_centre * toward_centre);
	float band = exp(-(b * b) / (width * width)) * (0.25 + 0.75 * pow(toward_centre, 3.0));
	float grain = 0.55 * noise(g * 9.0) + 0.3 * noise(g * 23.0) + 0.15 * noise(g * 57.0);
	band *= 0.25 + 1.2 * grain * grain;  // clumpy: star clouds and gaps
	float rift = exp(-pow((b - radians(1.0)) / radians(3.5), 2.0)) * smoothstep(0.6, 0.95, toward_centre);
	band *= 1.0 - 0.45 * rift * (0.6 + 0.8 * noise(g * 15.0));
	band *= smoothstep(0.0, 0.3, max(d.y, 0.0));
	return vec3(0.78, 0.82, 1.0) * band * 0.016;
}
