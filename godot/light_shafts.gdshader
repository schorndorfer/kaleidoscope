// Light shafts: the air of a roofed room as a thin fog (a FogVolume per room, space.gd).
// Godot lights the fog with the sun and its shadow map, so the air glows only where the sun
// reaches it; this gives the air the glass's colour along the way (glass_light.gdshaderinc),
// so the shafts through stained glass are coloured, and white through an open door.
shader_type fog;

#define GLASS_LOD 2.0
#include "res://glass_light.gdshaderinc"

uniform float density = 0.03;
uniform float beams = 1.0; // how brightly the sun shows in this room's air (its "haze")
uniform vec3 lamplight = vec3(0.0); // lit lamps (lamps.gd) outshine the moon: the air as it is

void fog() {
	DENSITY = density;
	// Brighter, not denser: thicker air would also hide the walls behind it.
	ALBEDO = mix(glass_tint(WORLD_POSITION) * beams, vec3(1.0), min(lamplight.r, 1.0));
}
