extends RefCounted

const ARBRE := preload("res://assets/models/nature/NAT_Tree_01.glb")
const ROCHE := preload("res://assets/models/nature/NAT_Rock_01.glb")
const LANTERNE := preload("res://assets/models/props/PROP_Lantern_01.glb")
const CLOTURE := preload("res://assets/models/props/PROP_Fence_01.glb")
const CAISSE := preload("res://assets/models/props/PROP_Crate_01.glb")


func planter(parent: Node3D, terrain: RefCounted, obstacles: Array[Rect2]) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = terrain.graine
	var forets: Array[Transform3D] = []
	var pierres: Array[Transform3D] = []
	for groupe in [Vector2(-24,-22), Vector2(-23,23), Vector2(20,16), Vector2(19,-21), Vector2(-2,24)]:
		for i in range(5):
			var p: Vector2 = groupe + Vector2(rng.randfn(0,3.1), rng.randfn(0,3.2))
			if disponible(p, terrain, obstacles) and absf(p.x-terrain.rive(p.y)) > 4.2:
				forets.append(pose(terrain,p,rng.randf_range(0,TAU),rng.randf_range(0.72,1.14)))
	for i in range(15):
		var z := rng.randf_range(-29,29)
		if absf(z-terrain.PONT_Z) < 2.6:
			continue
		var p := Vector2(terrain.rive(z)+(-1 if i%2==0 else 1)*rng.randf_range(2.8,4.0), z)
		pierres.append(pose(terrain,p,rng.randf_range(0,TAU),rng.randf_range(0.45,1.09)))
	for centre in [Vector2(-19,6),Vector2(-11,0),Vector2(4,10),Vector2(14,8)]:
		for i in range(4):
			var p: Vector2 = centre + Vector2(rng.randfn(0,1.3),rng.randfn(0,1.2))
			if disponible(p,terrain,obstacles) and terrain.hauteur(p.x,p.y) > -.25:
				forets.append(pose(terrain,p,rng.randf_range(0,TAU),rng.randf_range(.16,.27)))
	instancier(parent,ARBRE,forets)
	instancier(parent,ROCHE,pierres)
	for p in [Vector2(-9,3), Vector2(-18,9), Vector2(2,-4), Vector2(14,-4)]:
		placer(parent, LANTERNE, terrain, p, 0.3)
	for p in [Vector2(-17,8), Vector2(-5,-1)]:
		placer(parent, CAISSE, terrain, p, 0.38)
	for p in [Vector2(-21,8),Vector2(-22.6,8),Vector2(-24.2,8)]:
		placer(parent, CLOTURE, terrain, p, 0.1)
	herbes(parent, terrain, obstacles, rng)
	fleurs(parent, terrain, obstacles, rng)


func disponible(p: Vector2, terrain: RefCounted, obstacles: Array[Rect2]) -> bool:
	return maxf(absf(p.x),absf(p.y)) < terrain.taille*0.48 and terrain.chemin(p) > 1.6 and not obstacles.any(func(rect: Rect2) -> bool: return rect.grow(1.0).has_point(p))


func placer(parent: Node3D, scene: PackedScene, terrain: RefCounted, p: Vector2, rotation: float, echelle := 1.0) -> void:
	var objet := scene.instantiate() as Node3D
	parent.add_child(objet)
	objet.position = Vector3(p.x,terrain.hauteur(p.x,p.y),p.y)
	objet.rotation.y = rotation
	objet.scale = Vector3.ONE*echelle


func pose(terrain: RefCounted,p: Vector2,angle: float,echelle: float) -> Transform3D:
	return Transform3D(Basis(Vector3.UP,angle).scaled(Vector3.ONE*echelle),Vector3(p.x,terrain.hauteur(p.x,p.y),p.y))


func instancier(parent: Node3D, scene: PackedScene, poses: Array[Transform3D]) -> void:
	var source := scene.instantiate() as Node3D
	parent.add_child(source)
	for partie in source.find_children("*","MeshInstance3D",true,false):
		var lot := MultiMesh.new()
		lot.transform_format = MultiMesh.TRANSFORM_3D
		lot.mesh = partie.mesh
		lot.instance_count = poses.size()
		for i in range(poses.size()):
			lot.set_instance_transform(i, poses[i]*partie.global_transform)
		var distant := MultiMeshInstance3D.new()
		distant.multimesh = lot
		parent.add_child(distant)
	parent.remove_child(source)
	source.free()


func herbes(parent: Node3D, terrain: RefCounted, obstacles: Array[Rect2], rng: RandomNumberGenerator) -> void:
	var vertices := PackedVector3Array()
	for angle in [0.0, 2.1, 4.2]:
		for v in [Vector3(-.12,0,0),Vector3(.1,0,0),Vector3(.07,.46,0)]:
			vertices.append(v.rotated(Vector3.UP,angle))
	var surfaces := []
	surfaces.resize(Mesh.ARRAY_MAX)
	surfaces[Mesh.ARRAY_VERTEX] = vertices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,surfaces)
	var mat := StandardMaterial3D.new()
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	mat.albedo_color = Color("#90a759")
	var lot := MultiMesh.new()
	lot.transform_format = MultiMesh.TRANSFORM_3D
	lot.use_colors = true
	lot.mesh = mesh
	var positions: Array[Vector2] = []
	for i in range(terrain.densite*3):
		var centre := Vector2(rng.randf_range(-25,23),rng.randf_range(-27,27))
		var p := centre if i % 3 == 0 else Vector2(terrain.rive(centre.y)-rng.randf_range(3.3,7.2),centre.y)
		if disponible(p,terrain,obstacles) and terrain.hauteur(p.x,p.y) > -0.2:
			positions.append(p)
		if positions.size() >= terrain.densite:
			break
	lot.instance_count = positions.size()
	for i in range(positions.size()):
		var p := positions[i]
		var base := Basis(Vector3.UP,rng.randf_range(0,TAU)).scaled(Vector3.ONE*rng.randf_range(.5,1.35))
		lot.set_instance_transform(i,Transform3D(base,Vector3(p.x,terrain.hauteur(p.x,p.y),p.y)))
		lot.set_instance_color(i, Color("#c2d396").lerp(Color("#759643"),rng.randf()))
	var groupe := MultiMeshInstance3D.new()
	groupe.name = "Herbes"
	groupe.multimesh = lot
	groupe.material_override = mat
	groupe.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(groupe)


func pont(parent: Node3D, terrain: RefCounted) -> void:
	var centre: float = terrain.rive(terrain.PONT_Z)
	var planche := BoxMesh.new()
	planche.size = Vector3(.31,.15,2.55)
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.albedo_color = Color("#b18259")
	var lot := MultiMesh.new()
	lot.transform_format = MultiMesh.TRANSFORM_3D
	lot.use_colors = true
	lot.mesh = planche
	lot.instance_count = 31
	for i in range(lot.instance_count):
		lot.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(centre+(i-15)*.30,.085,terrain.PONT_Z)))
		lot.set_instance_color(i,Color.WHITE.lerp(Color("#a97752"), float(i%4)/5.0))
	var tablier := MultiMeshInstance3D.new()
	tablier.name = "Pont"
	tablier.multimesh = lot
	tablier.material_override = mat
	parent.add_child(tablier)
	var corps := StaticBody3D.new()
	var collision := CollisionShape3D.new()
	var volume := BoxShape3D.new()
	volume.size = Vector3(9.31,.15,2.55)
	collision.shape = volume
	corps.position = Vector3(centre,.085,terrain.PONT_Z)
	parent.add_child(corps)
	corps.add_child(collision)
	for cote in [-1,1]:
		for i in range(5):
			var segment := CLOTURE.instantiate() as Node3D
			parent.add_child(segment)
			segment.position = Vector3(centre+(i-2)*1.72,.16,terrain.PONT_Z+cote*1.23)
			segment.scale.y = .73


func fleurs(parent: Node3D, terrain: RefCounted, obstacles: Array[Rect2], rng: RandomNumberGenerator) -> void:
	var boutons := SphereMesh.new()
	boutons.radial_segments = 5
	boutons.rings = 2
	boutons.radius = .075
	boutons.height = .12
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	var lot := MultiMesh.new()
	lot.transform_format = MultiMesh.TRANSFORM_3D
	lot.use_colors = true
	lot.mesh = boutons
	var points: Array[Vector2] = []
	for centre in [Vector2(-18,8),Vector2(-10,6),Vector2(-5,-1),Vector2(4,6),Vector2(13,-5)]:
		for i in range(14):
			var p: Vector2 = centre + Vector2(rng.randfn(0,1.2),rng.randfn(0,1.15))
			if disponible(p,terrain,obstacles) and terrain.hauteur(p.x,p.y) > -.25:
				points.append(p)
	lot.instance_count = points.size()
	for i in range(points.size()):
		var p := points[i]
		lot.set_instance_transform(i,Transform3D(Basis.IDENTITY,Vector3(p.x,terrain.hauteur(p.x,p.y)+.055,p.y)))
		lot.set_instance_color(i,[Color("#eed08a"),Color("#deb8c9"),Color("#b9a5d4")][i%3])
	var fleurs_au_sol := MultiMeshInstance3D.new()
	fleurs_au_sol.name = "Fleurs"
	fleurs_au_sol.multimesh = lot
	fleurs_au_sol.material_override = mat
	fleurs_au_sol.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(fleurs_au_sol)
