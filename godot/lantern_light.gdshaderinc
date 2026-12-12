// The drafting table's lamp (pl-0z9.10; lantern.gd): the colour its glass gives the light it
// throws on a point, as web/src/lantern.ts's tint and the core's glass_at (persia/lantern.py).
// The ray from the flame leaves through one of the panes (its glass, lead and all), through
// the pierced cap above (small round holes in three rings), or through the open base (plain).
// Each includer declares `varying vec3 world_pos;`.

uniform float lantern_on = 0.0;
uniform vec3 lantern_flame = vec3(0.0);
uniform vec4 lantern_shape = vec4(0.19, 0.5, 1.45, 8.0); // radius, glass height, its foot, sides
uniform sampler2D lantern_glass : source_color, filter_linear_mipmap, repeat_enable;

const float LANTERN_CAP_HOLES = 24.0;

vec3 lantern_tint(vec3 P) {
	// From the flame to P in the map's frame (z north), where the core's rule is written.
	vec3 D = vec3(P.x - lantern_flame.x, P.y - lantern_flame.y, lantern_flame.z - P.z);
	float radius = lantern_shape.x;
	float sides = lantern_shape.w;
	float step_ = 2.0 * PI / sides;
	float apothem = radius * cos(PI / sides);
	float pane = 2.0 * radius * sin(PI / sides);
	float across = max(length(D.xz), 1e-6);
	float theta = fract(atan(D.z, D.x) / (2.0 * PI)) * 2.0 * PI;
	float k = min(floor(theta / step_), sides - 1.0);
	float normal_ = (k + 0.5) * step_;
	float t = apothem / max(D.x * cos(normal_) + D.z * sin(normal_), 1e-6);
	float y = lantern_flame.y + t * D.y;
	float bottom = lantern_shape.z;
	float top = bottom + lantern_shape.y;
	if (y < bottom) {
		return vec3(1.0);
	}
	if (y > top) {
		float lowest = atan(top - lantern_flame.y, apothem);
		float cv = clamp((atan(D.y, across) - lowest) / (PI / 2.0 - lowest), 0.0, 1.0);
		vec2 h = vec2(fract(theta / (2.0 * PI) * LANTERN_CAP_HOLES) - 0.5, (fract(cv * 3.0) - 0.5) * 0.7);
		float hole = smoothstep(0.2, 0.14, length(h));
		return vec3(cv < 0.95 ? hole : 0.0);
	}
	vec2 s = vec2(t * D.x - radius * cos(k * step_), t * D.z - radius * sin(k * step_));
	float u = (k + min(length(s) / pane, 1.0)) / sides;
	float v = (y - bottom) / lantern_shape.y;
	return texture(lantern_glass, vec2(u, 1.0 - v)).rgb;
}
