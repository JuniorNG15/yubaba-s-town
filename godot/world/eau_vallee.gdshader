shader_type spatial;
render_mode cull_disabled;
varying vec2 lit;
varying float chute;

void vertex() {
	lit = UV;
	chute = COLOR.r;
}

void fragment() {
	float rive = smoothstep(0.28, 0.54, abs(lit.x - 0.5));
	float courant = lit.y - TIME * 0.62;
	float rythme = sin(courant * 1.7 + lit.x * 7.0 + sin(courant * 0.21) * 2.1);
	float nervure = sin(lit.x * 29.0 - courant * 0.72 + sin(courant * 0.85));
	float rides = smoothstep(0.72, 0.98, rythme * 0.55 + nervure * 0.45)
		* (0.38 + 0.62 * sin(courant * 0.31 + lit.x * 9.0) * sin(courant * 0.31 + lit.x * 9.0));
	vec3 eau = mix(vec3(0.043, 0.22, 0.33), vec3(0.13, 0.36, 0.38), rive * 0.75);
	vec3 ecume = mix(vec3(0.25, 0.55, 0.63), vec3(0.72, 0.86, 0.87), 0.45 + nervure * 0.25);
	float bassin = exp(-pow((lit.y + 73.8) * 0.40, 2.0)) * (1.0 - rive);
	ALBEDO = mix(eau + rides * vec3(0.045, 0.08, 0.09), ecume, max(chute, bassin * (0.32 + rides)));
	ROUGHNESS = 0.78;
	SPECULAR = 0.23;
}
