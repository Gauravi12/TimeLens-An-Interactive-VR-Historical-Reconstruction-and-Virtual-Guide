shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

uniform vec4 water_color : source_color = vec4(0.05, 0.12, 0.13, 0.90);
uniform sampler2D normal_tex : hint_normal;
uniform float normal_scale = 0.08;
uniform float uv_tiling = 0.25;
uniform float ripple_speed = 0.03;

void fragment() {
	vec3 world_pos = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec2 wuv = world_pos.xz * uv_tiling;
	vec2 uv1 = wuv + vec2(TIME * ripple_speed, TIME * ripple_speed * 0.6);
	vec2 uv2 = wuv * 1.4 - vec2(TIME * ripple_speed * 0.7, TIME * ripple_speed * 0.4);

	vec3 n1 = texture(normal_tex, uv1).xyz * 2.0 - 1.0;
	vec3 n2 = texture(normal_tex, uv2).xyz * 2.0 - 1.0;
	vec3 n_blend = normalize(vec3((n1.xy + n2.xy) * 0.5, 1.0));

	float fresnel = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 3.0);
	ALBEDO = mix(water_color.rgb, vec3(0.45, 0.56, 0.68), fresnel * 0.45);
	ROUGHNESS = 0.12;
	METALLIC = 0.12;
	SPECULAR = 0.75;
	NORMAL_MAP = n_blend * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = normal_scale;
	ALPHA = water_color.a;
}
