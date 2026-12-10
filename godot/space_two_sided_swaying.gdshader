// space_two_sided.gdshader for what sways in the wind: see space_swaying.gdshader.
shader_type spatial;
render_mode diffuse_lambert, specular_disabled, cull_disabled;

#define TWO_SIDED
#define SWAYS
#include "res://space.gdshaderinc"
