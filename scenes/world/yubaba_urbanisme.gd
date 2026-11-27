extends "res://scenes/world/yubaba_valley.gd"

const Urbanisme := preload("res://godot/world/plan_urbanisme.gd")
const ROCHE := preload("res://assets/models/nature/NAT_Rock_01.glb")
const BATIS_EXISTANTS := ["H01","M01","PUI"]
var bloc := BoxMesh.new()


func creer_plan() -> RefCounted:
	return Urbanisme.new()


func obstacles_decoratifs() -> Array[Rect2]:
	var emprises: Array[Rect2] = []
	for code in Urbanisme.PARCELLES:
		if code in BATIS_EXISTANTS:
			continue
		var parcelle: Array = Urbanisme.PARCELLES[code]
		var p: Vector2 = parcelle[0]
		var demi: Vector2 = parcelle[1]
		emprises.append(Rect2(p-demi,demi*2))
	return emprises


func creer_village() -> void:
	super.creer_village()
	var racine := Node3D.new()
	racine.name = "PrévisualisationUrbanisme"
	add_child(racine)
	var bois := materiau(Color("#80694e"))
	var pierre := materiau(Color("#867e6d"))
	var enduit := materiau(Color("#b49b7e"))
	var toile := materiau(Color("#987753"))
	for code in Urbanisme.PARCELLES:
		if code in BATIS_EXISTANTS:
			continue
		var parcelle: Array = Urbanisme.PARCELLES[code]
		var p: Vector2 = parcelle[0]
		var taille: Vector2 = parcelle[1]*2
		var y: float = parcelle[2]
		if code.begins_with("M"):
			volume(racine,code,Vector3(taille.x,.9,taille.y),Vector3(p.x,y+.40,p.y),bois)
			volume(racine,"Couverture",Vector3(taille.x+.25,.18,taille.y+.35),Vector3(p.x,y+1.95,p.y),toile)
			for x in [-1,1]:
				volume(racine,"Support",Vector3(.10,1.6,.10),Vector3(p.x+x*taille.x*.44,y+1.05,p.y),bois)
			continue
		var h := 2.65 if code.begins_with("H") else 3.1
		volume(racine,code,Vector3(taille.x,h,taille.y),Vector3(p.x,y+h*.5-.16,p.y),enduit if p.y<0 else bois)
		volume(racine,"Socle",Vector3(taille.x+.12,.34,taille.y+.12),Vector3(p.x,y-.08,p.y),pierre)
	for jardin in Urbanisme.JARDINS:
		for i in range(3):
			var p: Vector2 = jardin.position+Vector2(1.0+i*(jardin.size.x-1.5)/3,jardin.size.y*.5)
			volume(racine,"Plantation",Vector3(.65,.17,jardin.size.y-.45),Vector3(p.x,terrain.hauteur(p.x,p.y)+.09,p.y),bois)
	for p in [Vector2(-19,6),Vector2(-10,7),Vector2(31,-8),Vector2(-38,-9)]:
		volume(racine,"Banc",Vector3(1.9,.45,.43),Vector3(p.x,terrain.hauteur(p.x,p.y)+.20,p.y),bois)
	soutenement(racine,Vector2(-48,-12),Vector2(-43,-12.7),8.35,pierre)
	soutenement(racine,Vector2(-38,-8.1),Vector2(-32,-8.9),8.15,pierre)
	soutenement(racine,Vector2(-28,-5.2),Vector2(-25,-4.5),6.4,pierre)
	for i in range(17):
		var cascade := i<10
		var z := (-83.5+i*1.05) if cascade else (-8.5+(i-10)*3.2)
		var signe := -1 if i%3==0 else 1
		var x: float = terrain.rive(z)+signe*(terrain.largeur(z)+(.4+float(i%4)*.54))
		var rocher := ROCHE.instantiate() as Node3D
		rocher.position = Vector3(x,terrain.hauteur(x,z)-.31,z)
		rocher.scale = Vector3(1.2+i%3,1.55+i%2,1.1+i%4*.33) if cascade else Vector3(1.25,.75,1.55)
		rocher.rotation.y = i*1.73
		for vue in rocher.find_children("*","MeshInstance3D",true,false):
			vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		racine.add_child(rocher)
	regrouper_volumes(racine)


func volume(parent: Node3D, nom: String, taille: Vector3, centre: Vector3, mat: Material) -> MeshInstance3D:
	var vue := MeshInstance3D.new()
	vue.name = nom
	vue.mesh = bloc
	vue.scale = taille
	vue.material_override = mat
	vue.position = centre
	vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(vue)
	return vue


func regrouper_volumes(parent: Node3D) -> void:
	var lots := {}
	for enfant in parent.get_children():
		if not enfant is MeshInstance3D or enfant.mesh != bloc:
			continue
		var p: Vector3 = enfant.position
		var id := Vector3i(floori(p.x/18.0),floori(p.z/18.0),enfant.material_override.get_instance_id())
		if not lots.has(id):
			lots[id] = [enfant.material_override,[]]
		lots[id][1].append(enfant.transform)
		parent.remove_child(enfant)
		enfant.queue_free()
	for lot in lots.values():
		var ensemble := MultiMesh.new()
		ensemble.transform_format = MultiMesh.TRANSFORM_3D
		ensemble.mesh = bloc
		ensemble.instance_count = lot[1].size()
		for i in range(ensemble.instance_count):
			ensemble.set_instance_transform(i,lot[1][i])
		var vue := MultiMeshInstance3D.new()
		vue.multimesh = ensemble
		vue.material_override = lot[0]
		vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(vue)


func soutenement(parent: Node3D, a: Vector2, b: Vector2, sommet: float, mat: Material) -> void:
	var n := ceili(a.distance_to(b)/1.2)
	for i in range(n):
		var p := a.lerp(b,(i+.5)/n)
		var bas: float = minf(sommet-.24,terrain.hauteur(p.x,p.y)-.26)
		var h := sommet-bas
		var module := volume(parent,"Soutènement",Vector3(a.distance_to(b)/n+.03,h,.46),Vector3(p.x,bas+h*.5,p.y),mat)
		module.rotation.y = -(b-a).angle()


func altitude_horizon(p: Vector3,rang: int) -> float:
	var h := super.altitude_horizon(p,rang)
	if rang == 0:
		return h
	var angle := atan2(p.z,p.x)
	return h + 6.2*sin(angle*11.0+rang*.9) + 3.7*sin(angle*31.0-.55*rang)


func _process(delta: float) -> void:
	super._process(delta)
	if controle_camera.mode == 0:
		return
	var objectif: Vector3 = controle_camera.cible
	var hausse := 0.0
	for t in [.25,.46,.68,.85]:
		var p := objectif.lerp(camera.position,t)
		hausse = maxf(hausse,(terrain.hauteur(p.x,p.z)+.48-p.y)/t)
	if hausse > 0.0:
		camera.position.y += minf(hausse,5.0)
		camera.look_at(objectif)
