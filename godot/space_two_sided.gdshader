// A glTF material marked double-sided (the dome's shell, the trees, the columns): the space
// shader with back faces drawn, a back face lit as outside (space.gdshaderinc).
shader_type spatial;
render_mode diffuse_lambert, specular_disabled, cull_disabled;

#define TWO_SIDED
#include "res://space.gdshaderinc"
