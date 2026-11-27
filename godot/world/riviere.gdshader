shader_type spatial;
render_mode cull_disabled;
varying vec2 p;

void vertex() {
	p = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

void fragment() {
	float vague = sin(p.y * 2.2 - TIME * 1.3 + sin(p.x * 1.45) * 2.2);
	float ride = sin(p.x * 4.3 + p.y * 0.77 + TIME * 0.8);
	float lisere = smoothstep(0.84, 1.0, vague * 0.71 + ride * 0.29);
	ALBEDO = mix(vec3(0.041, 0.22, 0.32), vec3(0.21, 0.45, 0.50), 0.48 + vague * 0.17)
		+ vec3(0.052, 0.093, 0.096) * lisere;
	ROUGHNESS = 0.78;
	SPECULAR = 0.22;
}
