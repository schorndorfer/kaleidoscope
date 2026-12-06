// Every opaque surface of a core-exported space, lit through the stained glass: see
// space.gdshaderinc. Back faces are culled; space_two_sided.gdshader draws them.
shader_type spatial;
render_mode diffuse_lambert, specular_disabled;

#include "res://space.gdshaderinc"
