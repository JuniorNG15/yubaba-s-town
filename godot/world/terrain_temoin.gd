extends RefCounted

const PONT_Z := -3.0
const TRACE := [
	[Vector2(-24, -19), Vector2(-20, -6), Vector2(-14, 1), Vector2(-13, 10), Vector2(-16, 19)],
	[Vector2(-28, 16), Vector2(-18, 10), Vector2(-10, 7), Vector2(-4, 3), Vector2(2, -3), Vector2(15, -3), Vector2(21, -9)],
	[Vector2(-14, 1), Vector2(-8, 0), Vector2(-4, 3), Vector2(-3, 12)],
]
var taille := 64
var graine := 618
var relief := 1.0
var largeur_chemin := 1.45
var densite := 420
var bruit := FastNoiseLite.new()


func configurer() -> void:
	bruit.seed = graine
	bruit.frequency = 0.075


func rive(z: float) -> float:
	return 9.2 + 2.0 * sin(z * 0.17) + 0.46 * sin(z * 0.42)


func hauteur(x: float, z: float) -> float:
	var distance := absf(x - rive(z))
	var colline := exp(-Vector2(x + 24, z + 19).length_squared() / 150.0) * 3.8
	var plaine := smoothstep(9.0, 19.0, Vector2(x + 12, z - 3).length())
	var fond := relief * (colline + plaine * bruit.get_noise_2d(x, z) * 1.9)
	return lerpf(-1.32 + 0.16 * bruit.get_noise_2d(x * 2, z), fond, smoothstep(1.7, 4.3, distance))


func hauteur_marche(x: float, z: float) -> float:
	if absf(z - PONT_Z) < 1.3 and absf(x - rive(PONT_Z)) < 4.65:
		return 0.16
	return hauteur(x, z)


func chemin(p: Vector2) -> float:
	var d := maxf(0.0, p.distance_to(Vector2(-7, 4)) - 3.0)
	for ligne in TRACE:
		for i in range(ligne.size() - 1):
			d = minf(d, p.distance_to(Geometry2D.get_closest_point_to_segment(p, ligne[i], ligne[i+1])))
	return d


func couleur(p: Vector2) -> Color:
	var n := bruit.get_noise_2d(p.x * 3, p.y * 3)
	var herbe := Color("#627641").lerp(Color("#95a254"), n * 0.5 + 0.5)
	var terre := Color("#947658").lerp(Color("#bea17b"), 0.5 + n * 0.5)
	var sentier := 1.0-smoothstep(largeur_chemin * 0.60, largeur_chemin * 1.42, chemin(p) + 0.23*n)
	var berge := 1.0-smoothstep(2.5, 4.35, absf(p.x-rive(p.y)) + n * 0.5)
	return herbe.lerp(terre, maxf(sentier, berge))


func construire(parent: Node3D) -> void:
	configurer()
	var maillage := SurfaceTool.new()
	maillage.begin(Mesh.PRIMITIVE_TRIANGLES)
	var demi := taille / 2
	var axe := range(-demi-48,-demi,4) + range(-demi,demi+1) + range(demi+4,demi+49,4)
	var cote := axe.size()
	for z in axe:
		for x in axe:
			var p := Vector2(x, z)
			maillage.set_color(couleur(p))
			maillage.add_vertex(Vector3(p.x, hauteur(p.x, p.y), p.y))
	for z in range(cote-1):
		for x in range(cote-1):
			var i := z*cote+x
			for index in [i,i+1,i+cote,i+1,i+cote+1,i+cote]:
				maillage.add_index(index)
	maillage.generate_normals()
	var sol := MeshInstance3D.new()
	sol.name = "Relief"
	sol.mesh = maillage.commit()
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true
	mat.roughness = 1
	sol.material_override = mat
	parent.add_child(sol)
	construire_eau(parent)


func construire_eau(parent: Node3D) -> void:
	var strip := SurfaceTool.new()
	strip.begin(Mesh.PRIMITIVE_TRIANGLES)
	var longueur := taille + 96
	for i in range(longueur+1):
		var z := float(i) - longueur*0.5
		var demi := 3.0 + 0.23*sin(z*.43)
		for cote in [-1,1]:
			strip.add_vertex(Vector3(rive(z)+cote*demi, -0.57, z))
	for i in range(longueur):
		var a := i*2
		for j in [a,a+1,a+2,a+1,a+3,a+2]:
			strip.add_index(j)
	strip.generate_normals()
	var eau := MeshInstance3D.new()
	eau.name = "Riviere"
	eau.mesh = strip.commit()
	eau.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://godot/world/riviere.gdshader")
	eau.material_override = mat
	parent.add_child(eau)
