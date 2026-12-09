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
// The night's fill (pl-gdo.4): the room has no roof, so starlight and airglow fall in from
// the sky overhead, cool and faint, under the lamp's warm key. sky_fill is the sky's radiance;
// a surface sees the share of it the open top lets in (its view factor): about 0.41 at the
// floor's middle (the parallel-rectangle formula, a 5 x 4 m opening 3 m up), 0.24 at a wall's
// foot and 0.5 at its top. (0.5 + 0.5 n.y) x mix(0.4, 1, y / room_height) follows those within
// about 0.04, ignoring what stands in the room.
uniform vec3 sky_fill = vec3(0.08, 0.104, 0.18);
uniform float room_height = 3.0;

vec3 night_fill(vec3 P, vec3 N) {
	float facing = 0.5 + 0.5 * N.y;
	float open = mix(0.4, 1.0, clamp(P.y / room_height, 0.0, 1.0));
	return sky_fill * facing * open;
}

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
