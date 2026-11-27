extends RefCounted

const ARBRE := preload("res://assets/models/nature/NAT_Tree_01.glb")
const ROCHE := preload("res://assets/models/nature/NAT_Rock_01.glb")
var arbre := []
var roche := []
var conifere: ArrayMesh
var herbe: ArrayMesh
var fleurs: ArrayMesh
var fougeres: ArrayMesh
var mat_vert: StandardMaterial3D


func _init() -> void:
	arbre = morceaux(ARBRE)
	roche = morceaux(ROCHE)
	conifere = feuillage()
	herbe = tiges()
	fleurs = tiges(true)
	fougeres = frondes()
	mat_vert = StandardMaterial3D.new()
	mat_vert.vertex_color_use_as_albedo = true
	mat_vert.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat_vert.roughness = 1


func morceaux(scene: PackedScene) -> Array:
	var source := scene.instantiate() as Node3D
	var resultat := []
	for partie in source.find_children("*","MeshInstance3D",true,false):
		var pose: Transform3D = partie.transform
		var parent := partie.get_parent()
		while parent != source:
			pose = parent.transform*pose
			parent = parent.get_parent()
		resultat.append([partie.mesh,pose])
	source.free()
	return resultat


func construire(plan: RefCounted,id: Vector2i,origine: Vector2i) -> Node3D:
	var racine := Node3D.new()
	racine.name = "Secteur_%d_%d" % [id.x,id.y]
	var rng := RandomNumberGenerator.new()
	rng.seed = 6143+id.x*1439+id.y*7919
	var feuillus: Array[Transform3D] = []
	var sapins: Array[Transform3D] = []
	var pierres: Array[Transform3D] = []
	var roseaux: Array[Transform3D] = []
	var prairie: Array[Transform3D] = []
	var floraison: Array[Transform3D] = []
	var sous_bois: Array[Transform3D] = []
	for i in range(248):
		var p := Vector2(origine)+Vector2(rng.randf_range(0,64),rng.randf_range(0,64))
		var h: float = plan.hauteur(p.x,p.y)
		var rive: float = absf(p.x-plan.rive(p.y))
		var chemin: float = plan.chemin(p)
		if h > 32 or chemin < 2.35 or plan.immerge(p.x,p.y):
			continue
		if plan.has_method("exclut_vegetation") and plan.exclut_vegetation(p):
			continue
		if plan.LIEUX.values().any(func(x: Vector2) -> bool: return x.distance_to(p)<5.3):
			continue
		var foret: float = plan.biome(p)
		var angle := rng.randf_range(0,TAU)
		if rive < plan.largeur(p.y)+3.2:
			if i%4 == 0:
				pierres.append(pose(p,h,angle,rng.randf_range(.6,1.75)))
			else:
				roseaux.append(pose(p,h,angle,rng.randf_range(1.2,2.1)).scaled_local(Vector3(.65,1.4,.65)))
		elif foret > rng.randf_range(.20,1.3):
			var taille := rng.randf_range(.78,1.35)
			if plan.has_method("exclut_vegetation") and i%4 == 0:
				sous_bois.append(pose(p+Vector2(.55,.4),h,angle,taille))
			if i%3 == 0 or h>14:
				sapins.append(pose(p,h,angle,taille))
			elif i%7 == 0:
				feuillus.append(pose(p,h,angle,taille*.23))
			elif i%5 == 0:
				sous_bois.append(pose(p,h,angle,taille))
			else:
				feuillus.append(pose(p,h,angle,taille))
		elif chemin < 7.0 or i%6 == 0:
			if i%5==0:
				floraison.append(pose(p,h,angle,rng.randf_range(.85,1.45)))
			else:
				prairie.append(pose(p,h,angle,rng.randf_range(.7,1.65)))
	for partie in arbre:
		lot(racine,partie[0],feuillus,partie[1],null)
		if not feuillus.is_empty():
			racine.get_child(-1).visibility_range_end = 78.0
	lot(racine,conifere,feuillus,Transform3D.IDENTITY,mat_vert)
	if not feuillus.is_empty():
		racine.get_child(-1).visibility_range_begin = 78.0
	for partie in roche:
		lot(racine,partie[0],pierres,partie[1],null)
	lot(racine,conifere,sapins,Transform3D.IDENTITY,mat_vert)
	lot(racine,herbe,prairie,Transform3D.IDENTITY,mat_vert)
	lot(racine,fleurs,floraison,Transform3D.IDENTITY,mat_vert)
	lot(racine,herbe,roseaux,Transform3D.IDENTITY,mat_vert)
	lot(racine,fougeres,sous_bois,Transform3D.IDENTITY,mat_vert)
	return racine


func pose(p: Vector2,h: float,angle: float,echelle: float) -> Transform3D:
	return Transform3D(Basis(Vector3.UP,angle).scaled(Vector3.ONE*echelle),Vector3(p.x,h,p.y))


func lot(parent: Node3D, mesh: Mesh, poses: Array[Transform3D], local: Transform3D, mat: Material) -> void:
	if poses.is_empty():
		return
	var ensemble := MultiMesh.new()
	ensemble.transform_format = MultiMesh.TRANSFORM_3D
	ensemble.mesh = mesh
	ensemble.instance_count = poses.size()
	for i in range(poses.size()):
		ensemble.set_instance_transform(i,poses[i]*local)
	var vue := MultiMeshInstance3D.new()
	vue.multimesh = ensemble
	vue.material_override = mat
	vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(vue)


func feuillage() -> ArrayMesh:
	var mesh := SurfaceTool.new()
	mesh.begin(Mesh.PRIMITIVE_TRIANGLES)
	for rang in range(3):
		var rayon := 1.16-rang*.22
		var h := .55+rang*.93
		for i in range(7):
			var a := float(i)*TAU/7.0
			var b := float(i+1)*TAU/7.0
			mesh.set_color(Color("#294f3a").lerp(Color("#638155"),float(rang)*.29+float(i%3)*.08).srgb_to_linear())
			for p in [Vector3(cos(a)*rayon,h,sin(a)*rayon),Vector3(0,h+2.1,0),Vector3(cos(b)*rayon,h,sin(b)*rayon)]:
				mesh.add_vertex(p)
	mesh.generate_normals()
	return mesh.commit()


func tiges(avec_fleurs := false) -> ArrayMesh:
	var mesh := SurfaceTool.new()
	mesh.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(5):
		var angle := float(i)*TAU/5.0
		var sommet := Vector3(.21,.43+float(i%3)*.09,0)
		mesh.set_color(Color("#74964d").srgb_to_linear())
		for p in [Vector3(-.10,0,0),Vector3(.10,0,0),sommet]:
			mesh.add_vertex(p.rotated(Vector3.UP,angle))
		if avec_fleurs:
			mesh.set_color([Color("#c76e73"),Color("#e3c686"),Color("#ab91cb")][i%3].srgb_to_linear())
			for p in [sommet+Vector3(-.16,.02,0),sommet+Vector3(.13,.01,0),sommet+Vector3(.02,.22,0)]:
				mesh.add_vertex(p.rotated(Vector3.UP,angle))
	mesh.generate_normals()
	return mesh.commit()


func frondes() -> ArrayMesh:
	var mesh := SurfaceTool.new()
	mesh.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(5):
		var angle := i*TAU/5.0
		for j in range(4):
			var u := (j+1)*.17
			var centre := Vector3(u,.5*sin(u*2.3),0)
			var largeur := (1.0-u)*.18
			mesh.set_color(Color("#547b42").lerp(Color("#8ba964"),u).srgb_to_linear())
			for signe in [-1.0,1.0]:
				for p in [centre,centre+Vector3(.12,.03,signe*largeur),centre+Vector3(.09,.04,0)]:
					mesh.add_vertex(p.rotated(Vector3.UP,angle))
	mesh.generate_normals()
	return mesh.commit()
