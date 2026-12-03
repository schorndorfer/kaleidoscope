// The hub's shadow lamp, shared by every surface it lights (lamp_light.gdshader, and the
// Book's pages, book_page.gdshader): a point light inside a glazed, pierced cylindrical shade.
// The ray from the lamp to a surface crosses the shade, and the pattern there colours the
// light, its lead lines throwing the pattern's shadows; through the open top and bottom the
// light is plain. Each includer declares `varying vec3 world_pos;` and sets it in vertex().

uniform vec3 lamp_position = vec3(0.0, 1.0, 0.0);
uniform float shade_radius = 0.14;
uniform float shade_height = 0.22; // centred on the lamp
uniform float shade_turn = 0.0; // radians: turning the shade turns the pattern on the walls
uniform sampler2D shade_glass : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 ambient = vec3(0.004, 0.005, 0.008); // the night, faintly through a window

vec3 shade_tint_at(vec3 P, float turn) {
	vec3 d = normalize(P - lamp_position);
	float across = length(d.xz);
	if (across < 1e-4) return vec3(1.0); // straight up or down: through the open ends
	float t = shade_radius / across; // where the ray leaves the cylinder
	float y = d.y * t;
	if (abs(y) > shade_height * 0.5) return vec3(1.0); // out through the top or bottom
	float u = (atan(d.z, d.x) + turn) / (2.0 * PI);
	float v = y / shade_height + 0.5;
	return texture(shade_glass, vec2(fract(u), 1.0 - v)).rgb;
}

vec3 shade_tint(vec3 P) {
	return shade_tint_at(P, shade_turn);
}
