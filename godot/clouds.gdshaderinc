// The cloud field over the open courts (pl-2rl.1), as core/weather.py defines it: a seamless
// noise read at two scales, each less its drift, mixed, and cut at a threshold. Global
// uniforms (project.godot's [shader_globals]), set each frame by clouds.gd: until it runs,
// the threshold is above any noise, so there are no clouds (render.gd's reference views).
global uniform sampler2D cloud_noise;
global uniform vec4 cloud_offsets; // each scale's drift in texture repeats: u1, v1, u2, v2
global uniform vec4 cloud_shape; // layer height (m), 1 / scale 1, 1 / scale 2, softness
global uniform vec4 cloud_mix; // weight 1, weight 2, threshold, the sun a dense cloud takes
global uniform float cloud_bounce; // the sun's share at the eye, for light that isn't traced

// The noise is stored at 16 bits: red the high byte, green the low (core/weather.cloud_image).
float cloud_noise_at(vec2 uv, float lod) {
	vec2 rg = textureLod(cloud_noise, uv, lod).rg;
	return (rg.r * 65280.0 + rg.g * 255.0) / 65535.0;
}

float cloud_density_lod(vec2 xz, float lod) {
	float n = cloud_mix.x * cloud_noise_at(xz * cloud_shape.y - cloud_offsets.xy, lod)
		+ cloud_mix.y * cloud_noise_at(xz * cloud_shape.z - cloud_offsets.zw, lod);
	return smoothstep(cloud_mix.z - cloud_shape.w, cloud_mix.z + cloud_shape.w, n);
}

// The share of the sun reaching P (world) along `sun` (unit, toward the sun) under the clouds.
float cloud_sun(vec3 P, vec3 sun) {
	if (sun.y <= 1e-4) return 1.0;
	vec2 at = P.xz + sun.xz * ((cloud_shape.x - P.y) / sun.y);
	return 1.0 - cloud_mix.w * cloud_density_lod(at, 0.0);
}
