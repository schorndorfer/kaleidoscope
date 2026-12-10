// The night sky behind the hub's stars (pl-gdo.3): black, with the Milky Way and a faint airglow
// at the horizon.
shader_type sky;

#include "res://milky_way.gdshaderinc"

uniform float milky_way = 1.0;
uniform float brightness = 1.0;    // the whole sky, for the night exposure
uniform vec3 airglow = vec3(0.004, 0.005, 0.008);

void sky() {
	float alt = max(EYEDIR.y, 0.0);
	vec3 light = milky_way_light(EYEDIR) * milky_way + airglow * exp(-alt * 8.0);
	COLOR = light * brightness * step(0.0, EYEDIR.y + 0.02);
}
