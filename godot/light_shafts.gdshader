// Light shafts: the air of a roofed room as a thin fog (a FogVolume per room, space.gd).
// Godot lights the fog with the sun and its shadow map, so the air glows only where the sun
// reaches it; this gives the air the glass's colour along the way (glass_light.gdshaderinc),
// so the shafts through stained glass are coloured, and white through an open door.
shader_type fog;

#define GLASS_LOD 2.0
#include "res://glass_light.gdshaderinc"

uniform float density = 0.03;

void fog() {
	DENSITY = density;
	ALBEDO = glass_tint(WORLD_POSITION);
}
