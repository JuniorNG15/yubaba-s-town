extends "res://scenes/world/yubaba_architecture_r.gd"

const MAISONS_MVP := {"H02":"A","H03":"C","H04":"B","H05":"C","H06":"A","H07":"B","H08":"A"}
const SERVICES := {"École":"B","Dispensaire":"A","Atelier":"C"}
const ETAL := preload("res://assets/models/buildings/BLD_Market_01.glb")
const JARDINIERE := preload("res://assets/models/architecture/MOD_Jardiniere_05B1.glb")
const HabitantsMVP := preload("res://godot/world/habitants_mvp.gd")
var modeles := {}
var acteurs := {}
var fabrique_habitants := HabitantsMVP.new()
var choix_habitant: OptionButton
var habitant_ids: Array = []
var derniere_interface := -1000
var dernier_tour_interface := -1
var obstacles_camera: Array[AABB] = []


func _ready() -> void:
	super._ready()
	if mode_zone!="Direct":
		tableau.onglets.current_tab = 2
		tableau.onglets.set_tab_disabled(0,true)


func poser(parent: Node3D,scene: PackedScene,nom: String,p: Vector3,echelle: Vector3,angle: float) -> Node3D:
	var objet := scene.instantiate() as Node3D
	objet.name = nom
	objet.position = p
	objet.scale = echelle
	objet.rotation.y = angle
	parent.add_child(objet)
	for vue in objet.find_children("*","MeshInstance3D",true,false):
		vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return objet


func maison(parent: Node3D,code: String,lettre: String,p: Vector3,echelle: Vector3,angle: float) -> Node3D:
	if not modeles.has(lettre):
		modeles[lettre] = charger(lettre)
	var objet := poser(parent,modeles[lettre],"Prototype_"+code,p,echelle,angle)
	harmoniser_materiau(objet)
	return objet


func placer_prototype(parent: Node3D,code: String,p: Vector2,y: float) -> bool:
	var parcelle: Array = Urbanisme.PARCELLES[code]
	var acces: Vector2 = parcelle[3]-p
	var angle := atan2(acces.x,acces.y)
	if MAISONS_MVP.has(code):
		var s := .68 if MAISONS_MVP[code]=="B" else .77
		maison(parent,code,MAISONS_MVP[code],Vector3(p.x,y,p.y),Vector3(s,1,s),angle)
		if code in ["H02","H06","H08"]:
			poser(parent,JARDINIERE,"Fleurs_"+code,Vector3(p.x-.85,y+.12,p.y+.9),Vector3.ONE*.8,angle)
		return true
	if code.begins_with("M"):
		poser(parent,ETAL,"Étal_"+code,Vector3(p.x,y,p.y),Vector3(.49,.73,.52),angle)
		return true
	return code in ["ECO","DSP","ATL"]


func creer_batiment(nom: String) -> void:
	if not SERVICES.has(nom) and nom!="Puits":
		super.creer_batiment(nom)
		return
	var racine := Node3D.new()
	racine.name = nom
	racine.position = batiments[nom]["pos"]
	add_child(racine)
	var bois := materiau(Color("#674933"))
	if nom=="Puits":
		creer_puits(racine)
	else:
		maison(racine,nom,SERVICES[nom],Vector3.ZERO,Vector3(.79,1.02,.73),0)
		var accent := materiau({"École":Color("#57859b"),"Dispensaire":Color("#698450"),"Atelier":Color("#ad6e38")}[nom])
		ajouter_boite(racine,"Enseigne",Vector3(1.85,.39,.12),Vector3(0,2.66,1.45),accent)
		if nom=="Dispensaire":
			var clair := materiau(Color("#ece6cd"))
			ajouter_boite(racine,"Croix horizontale",Vector3(.58,.15,.08),Vector3(1.10,2.01,1.16),clair)
			ajouter_boite(racine,"Croix verticale",Vector3(.15,.58,.08),Vector3(1.10,2.01,1.18),clair)
		elif nom=="Atelier":
			ajouter_boite(racine,"Billot",Vector3(.45,.6,.4),Vector3(1.35,.30,1.7),bois)
			ajouter_boite(racine,"Enclume",Vector3(.67,.18,.29),Vector3(1.35,.69,1.7),materiau(Color("#4d5354")))
		else:
			var cloche := MeshInstance3D.new()
			var metal := CylinderMesh.new()
			metal.top_radius = .12
			metal.bottom_radius = .23
			metal.height = .34
			metal.radial_segments = 12
			cloche.mesh = metal
			cloche.material_override = materiau(Color("#be9447"))
			cloche.position = Vector3(0,3.22,1.29)
			racine.add_child(cloche)
	var etiquette := Label3D.new()
	etiquette.text = nom
	etiquette.font_size = 48
	etiquette.pixel_size = .0065
	etiquette.position = Vector3(0,2.95 if nom=="Puits" else 2.66,1.57)
	etiquette.billboard = BaseMaterial3D.BILLBOARD_ENABLED if nom=="Puits" else BaseMaterial3D.BILLBOARD_DISABLED
	racine.add_child(etiquette)
	for donnees in [["Entrance",Vector3(0,0,1.87)],["Arrival",Vector3(0,0,2.85)],["Waiting",Vector3(.8,0,3.1)]]:
		var repere := Marker3D.new()
		repere.name = donnees[0]
		repere.position = donnees[1]
		racine.add_child(repere)
	destinations[nom] = racine.get_node("Arrival")
	ajouter_fermeture(racine,Vector3(0,4.9,0))


func creer_village() -> void:
	super.creer_village()
	var decor := DecorTemoin.new()
	for p in [Vector2(-49,-24),Vector2(-21,19),Vector2(34,-11),Vector2(34,-9)]:
		decor.placer(self,DecorTemoin.CLOTURE,terrain,p,.09,.66)
	for p in [Vector2(-12,-6),Vector2(-7,7),Vector2(30,-11),Vector2(-33,29)]:
		decor.placer(self,DecorTemoin.CAISSE,terrain,p,.26,.65)
	for p in [Vector2(-49,-16),Vector2(-24,-1),Vector2(24,-5),Vector2(-28,31)]:
		decor.placer(self,DecorTemoin.LANTERNE,terrain,p,.27,.77)
	for p in [Vector2(-46,-27),Vector2(-23,18),Vector2(33,-10)]:
		decor.placer(self,JARDINIERE,terrain,p,-.13,1.13)
	for code in Urbanisme.PARCELLES:
		if code.begins_with("M") or code=="PUI":
			continue
		var parcelle: Array = Urbanisme.PARCELLES[code]
		var p: Vector2 = parcelle[0]
		var d: Vector2 = parcelle[1]*.88
		obstacles_camera.append(AABB(Vector3(p.x-d.x,parcelle[2],p.y-d.y),Vector3(d.x*2,4.0,d.y*2)))


func creer_habitant(h: PresentationState.Habitant) -> void:
	super.creer_habitant(h)
	if h.id==ID_MARA:
		return
	var visuel: VisuelHabitant = visuels[h.id]
	for enfant in visuel.personnage.get_children():
		if enfant is MeshInstance3D and enfant != visuel.anneau:
			enfant.hide()
		elif enfant is Label3D:
			enfant.position.y = 2.24
	var modele := fabrique_habitants.modele(h.nom)
	modele.name = "ActeurAnime"
	visuel.personnage.add_child(modele)
	fabrique_habitants.accessoire(modele,h.nom)
	var animation := modele.find_children("*","AnimationPlayer",true,false)[0] as AnimationPlayer
	for clip in ["Idle","Walk"]:
		animation.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	animation.play("Idle")
	var badge := Label3D.new()
	badge.name = "EtatSIR"
	badge.position.y = 2.47
	badge.pixel_size = .009
	badge.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	visuel.personnage.add_child(badge)
	acteurs[h.id] = {"modele":modele,"animation":animation,"dialogue":0.0}
	actualiser_badge(h)


func actualiser_visuel(id: String,type_evt: String) -> void:
	super.actualiser_visuel(id,type_evt)
	if acteurs.has(id) and type_evt in ["contamination","guerison","etat_sanitaire"]:
		actualiser_badge(habitants[id])

func actualiser_badge(h: PresentationState.Habitant) -> void:
	super.actualiser_badge(h)
	if not h.etat_sanitaire.is_empty():
		var badge: Label3D = visuels[h.id].personnage.get_node("EtatSIR")
		badge.text = h.etat_sanitaire


func appliquer_evenements(t: int,evenements: Array) -> void:
	super.appliquer_evenements(t,evenements)
	var intervenants := {}
	for evenement in evenements:
		if evenement.get("type") == "discussion_sociale":
			for participant in evenement.get("participants", []):
				intervenants[participant["id"]] = true
	for id in acteurs:
		var nom: String = habitants[id].nom
		if intervenants.has(id) or conv_tour.any(func(c: Dictionary) -> bool: return c.get("a")==nom or c.get("b")==nom):
			acteurs[id].dialogue = 1.1


func redemarrer() -> void:
	acteurs.clear()
	super.redemarrer()


func _process(delta: float) -> void:
	super._process(delta)
	eviter_facades()
	for id in acteurs:
		var acteur: Dictionary = acteurs[id]
		var animation: AnimationPlayer = acteur.animation
		if en_pause:
			animation.speed_scale = 0
			continue
		var visuel: VisuelHabitant = visuels[id]
		var direction := visuel.cible-visuel.pos
		direction.y = 0
		var marche := direction.length_squared()>.006 or routes.has(id)
		if direction.length_squared()>.006:
			acteur.modele.rotation.y = lerp_angle(acteur.modele.rotation.y,atan2(direction.x,direction.z),minf(delta*8,1))
		acteur.dialogue = maxf(0,acteur.dialogue-delta)
		var clip := "Walk" if marche else ("Talk" if acteur.dialogue>0 else "Idle")
		if animation.current_animation!=clip:
			animation.play(clip,.13)
		animation.speed_scale = 1.13 if marche else 1.0


func creer_interface() -> void:
	super.creer_interface()
	var barre := HBoxContainer.new()
	barre.position = Vector2(24,133)
	interface.add_child(barre)
	bouton_pause.reparent(barre,false)
	var rejeu := Button.new()
	rejeu.text = "Rejeu"
	rejeu.pressed.connect(redemarrer)
	barre.add_child(rejeu)
	var vitesse := OptionButton.new()
	vitesse.tooltip_text = "Vitesse de lecture des événements"
	for texte in ["0,5×","1×","2×"]:
		vitesse.add_item(texte)
	vitesse.select(1)
	vitesse.item_selected.connect(func(i: int) -> void: lecture.vitesse_lecture = [.5,1.0,2.0][i])
	barre.add_child(vitesse)
	choix_habitant = OptionButton.new()
	choix_habitant.add_item("Habitants")
	choix_habitant.tooltip_text = "Choisir un habitant et ouvrir sa fiche"
	choix_habitant.item_selected.connect(func(i: int) -> void:
		selection = "" if i==0 else habitant_ids[i-1]
		actualiser_details()
	)
	barre.add_child(choix_habitant)
	label_commandes.text = "F3 : suivre la sélection · H : masquer l’interface"


func actualiser_interface() -> void:
	var maintenant := Time.get_ticks_msec()
	if tour==dernier_tour_interface and maintenant-derniere_interface<160 and not validation:
		return
	dernier_tour_interface = tour
	derniere_interface = maintenant
	super.actualiser_interface()
	if mode_zone!="Direct":
		label_reseau.text = "Rejeu local · journal enregistré" if mode_zone=="Rejeu" else "Autonome · instantané local"
	if is_instance_valid(choix_habitant) and habitant_ids != habitants.keys():
		habitant_ids = habitants.keys()
		choix_habitant.clear()
		choix_habitant.add_item("Habitants")
		for id in habitant_ids:
			choix_habitant.add_item(habitants[id].nom)
	var index := habitant_ids.find(selection) + 1
	if is_instance_valid(choix_habitant) and index < choix_habitant.item_count:
		choix_habitant.select(index)


func cible_suivie() -> Node3D:
	var visuel: VisuelHabitant = visuels.get(selection)
	return visuel.personnage if visuel != null else super.cible_suivie()


func eviter_facades() -> void:
	if controle_camera.mode==0 or not is_instance_valid(camera):
		return
	var origine: Vector3 = controle_camera.cible
	var destination := camera.position
	var direction := origine.direction_to(destination)
	var distance := origine.distance_to(destination)
	for volume_batiment in obstacles_camera:
		if volume_batiment.has_point(origine):
			continue
		var coupe: Variant = volume_batiment.intersects_segment(origine,destination)
		if coupe != null:
			distance = minf(distance,maxf(.7,origine.distance_to(coupe)-.35))
	if distance+0.05 < origine.distance_to(destination):
		camera.position = origine+direction*distance
		camera.position.y = maxf(camera.position.y,terrain.hauteur_marche(camera.position.x,camera.position.z)+1.1)
		camera.look_at(origine)
