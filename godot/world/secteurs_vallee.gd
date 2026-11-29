extends Node3D

const PLAN := preload("res://godot/world/plan_vallee.gd")
const TAILLE := PLAN.SECTEUR
const DEPART := -PLAN.COTE / 2
const NOMBRE := PLAN.COTE / TAILLE
const RAYON_ENTREE := 76.0
const RAYON_SORTIE := 104.0
var plan: RefCounted
var fabrique: RefCounted
var permanents := {}
var actifs := {}
var attente: Array[Vector2i] = []
var journal: Array[Dictionary] = []
var statique := false
var dernier_chargement_ms := 0.0
var temps_pigment_ms := 0.0
var temps_maillages_ms := 0.0


func installer() -> void:
	var mat := StandardMaterial3D.new()
	var debut := Time.get_ticks_usec()
	mat.albedo_texture = pigment()
	temps_pigment_ms = (Time.get_ticks_usec()-debut)*.001
	debut = Time.get_ticks_usec()
	mat.roughness = 1.0
	for z in range(NOMBRE):
		for x in range(NOMBRE):
			var id := Vector2i(x,z)
			var origine := Vector2i(DEPART+x*TAILLE,DEPART+z*TAILLE)
			var sol := MeshInstance3D.new()
			sol.name = "Sol_%d_%d" % [x,z]
			sol.mesh = plan.carre(origine)
			sol.material_override = mat
			sol.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(sol)
			permanents[id] = origine
	temps_maillages_ms = (Time.get_ticks_usec()-debut)*.001


func pigment() -> ImageTexture:
	# Une texture commune donne des bords plus précis sans densifier la géométrie.
	const RESOLUTION := 512
	var image := Image.create_empty(RESOLUTION,RESOLUTION,false,Image.FORMAT_RGB8)
	for j in range(RESOLUTION):
		for i in range(RESOLUTION):
			var p := (Vector2(i,j)+Vector2.ONE*.5)*.5-Vector2.ONE*128.0
			image.set_pixel(i,j,plan.teinte(p,altitude_pigment(p)))
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)


func altitude_pigment(p: Vector2) -> float:
	return plan.hauteur(p.x,p.y)


func actualiser(cible: Vector3) -> void:
	var p := Vector2(cible.x,cible.z)
	attente.clear()
	for id in permanents:
		var centre := Vector2(permanents[id])+Vector2.ONE*TAILLE*.5
		var d2 := centre.distance_squared_to(p)
		if actifs.has(id):
			if not statique and d2 > RAYON_SORTIE*RAYON_SORTIE:
				var detail: Node3D = actifs[id]
				remove_child(detail)
				detail.queue_free()
				actifs.erase(id)
				tracer(id,"sortie",0)
		elif statique or d2 <= RAYON_ENTREE*RAYON_ENTREE:
			attente.append(id)
	attente.sort_custom(func(a: Vector2i,b: Vector2i) -> bool:
		var decalage := Vector2.ONE*TAILLE*.5
		return (Vector2(permanents[a])+decalage).distance_squared_to(p) < (Vector2(permanents[b])+decalage).distance_squared_to(p))
	if attente.is_empty():
		return
	var id := attente.pop_front() as Vector2i
	var debut := Time.get_ticks_usec()
	var noeud: Node3D = fabrique.construire(plan, id, permanents[id])
	add_child(noeud)
	actifs[id] = noeud
	dernier_chargement_ms = (Time.get_ticks_usec()-debut)/1000.0
	tracer(id,"entrée",dernier_chargement_ms)


func tracer(id: Vector2i,operation: String,ms: float) -> void:
	journal.append({"secteur": "%d-%d" % [id.x,id.y],"operation": operation,"ms":ms})
	if journal.size() > 220:
		journal.pop_front()
