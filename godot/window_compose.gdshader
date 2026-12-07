// A pattern drawn at the drafting table made into the hall's window glass (drafting.gd,
// pl-s35.11): kept where the window's mask says glass, the wooden frame laid over it, as the
// core's render_glass composes it (persia/glass.py window_mask_and_frame).
shader_type canvas_item;

uniform sampler2D mask : filter_linear;
uniform sampler2D frame : filter_linear;

void fragment() {
	vec4 pattern = texture(TEXTURE, UV);
	float glass = texture(mask, UV).a;
	vec4 wood = texture(frame, UV);
	vec3 rgb = mix(pattern.rgb, wood.rgb, wood.a);
	COLOR = vec4(rgb, max(glass, wood.a));
}
