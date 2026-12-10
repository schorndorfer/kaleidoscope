// space.gdshader for what sways in the wind (the trees, the beds' flowers). Its own shader
// because it moves: Godot redraws a lamp's shadows every frame if anything near it might, and
// everything else here is still (pl-7n6).
shader_type spatial;
render_mode diffuse_lambert, specular_disabled;

#define SWAYS
#include "res://space.gdshaderinc"
