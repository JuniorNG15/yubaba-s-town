extends "res://node_3d.gd"

const BATIMENTS_V2 := {
	"Maison": preload("res://scenes/buildings/BLD_House_02.tscn"),
	"Marché": preload("res://scenes/buildings/BLD_Market_02.tscn"),
}
const MARA := preload("res://assets/models/characters/CHR_Mara_02.glb")
const ID_MARA := "corvale-001"
const RUN_REFERENCE := "7a4df63c-5c2e-423e-bbff-e067c2dcaf93"

const TerrainTemoin = preload("res://godot/world/terrain_temoin.gd")
const DecorTemoin = preload("res://godot/world/decor_temoin.gd")
const NavigationTemoin = preload("res://godot/world/navigation_temoin.gd")
const CameraTemoin = preload("res://godot/world/camera_temoin.gd")

@export var graine_terrain := 618
@export_range(56, 96, 2) var taille_terrain := 64
@export var amplitude_relief := 1.0
@export var largeur_chemins := 1.45
@export var densite_herbes := 310

var terrain := TerrainTemoin.new()
var navigation := NavigationTemoin.new()
var controle_camera := CameraTemoin.new()
var rng := RandomNumberGenerator.new()
var destinations: Dictionary = {}
var routes: Dictionary = {}
var inspection: CanvasLayer
var statut_zone: Label
var texte_stats := 0.0
var mode_zone := "Direct"
var modele_mara: Node3D
var animation_mara: AnimationPlayer
var dialogue_restant := 0.0


func _ready() -> void:
	var arguments := OS.get_cmdline_user_args()
	if "--rejeu-reference" in arguments or "--autonome" in arguments:
		mode_zone = "Autonome" if "--autonome" in arguments else "Rejeu"
		run_filtre = RUN_REFERENCE
	super._ready()
	if mode_zone == "Direct":
		return
	if is_instance_valid(tableau):
		tableau.commandes_autorisees = false
		tableau.mesurer_delais_flux = false
		tableau.actualiser_delais()
		for enfant in tableau.get_children():
			if enfant is Timer:
				enfant.stop()
		tableau.suivi.cancel_request()
		for controle in [tableau.demarrer, tableau.arreter, tableau.contenu]:
			if controle is Button:
				controle.disabled = true
			else:
				controle.editable = false
		tableau.statut.text = "Inspection locale du journal"
	var chemin := "res://data/runs/" + RUN_REFERENCE + "/events.jsonl"
	if not FileAccess.file_exists(chemin):
		if mode_zone == "Rejeu":
			push_error("Journal de référence absent")
		return
	for ligne in FileAccess.get_file_as_string(chemin).split("\n", false):
		var evenement := EventStream.decoder(ligne)
		if mode_zone == "Rejeu" or evenement.get("tour", -1) == 0:
			ajouter_evenement(ligne)


func connecter_flux() -> void:
	if mode_zone == "Direct":
		super.connecter_flux()


func recevoir_flux(delta: float) -> void:
	if mode_zone == "Direct":
		super.recevoir_flux(delta)


func creer_village() -> void:
	terrain.graine = graine_terrain
	terrain.taille = taille_terrain
	terrain.relief = amplitude_relief
	terrain.largeur_chemin = largeur_chemins
	terrain.densite = densite_herbes
	rng.seed = graine_terrain
	terrain.construire(self)
	var disposition := {
		"Maison": Vector2(-17,5), "Marché": Vector2(-7,-3.5), "École": Vector2(-22,-10),
		"Atelier": Vector2(18,-8), "Dispensaire": Vector2(-17,15), "Puits": Vector2(-7,4)
	}
	var obstacles: Array[Rect2] = []
	for nom in presentation.lieux.DESTINATIONS:
		var p: Vector2 = disposition[nom]
		batiments[nom]["pos"] = Vector3(p.x,terrain.hauteur(p.x,p.y),p.y)
		creer_batiment(nom)
		var demi := Vector2(1.08,1.0) if nom == "Puits" else Vector2(.88,.48)
		if BATIMENTS_V2.has(nom):
			demi = Vector2(2.35,1.65)
		obstacles.append(Rect2(p-demi,demi*2).grow(.35))
	var decor := DecorTemoin.new()
	decor.pont(self,terrain)
	decor.planter(self,terrain,obstacles)
	navigation.construire(terrain,obstacles)


func creer_batiment(nom: String) -> void:
	if not BATIMENTS_V2.has(nom):
		var provisoire := Node3D.new()
		provisoire.name = nom
		provisoire.position = batiments[nom]["pos"]
		add_child(provisoire)
		if nom == "Puits":
			creer_puits(provisoire)
		else:
			var bois := materiau(Color("#62452d"))
			ajouter_boite(provisoire,"Poteau",Vector3(.13,1.85,.14),Vector3(0,.93,0),bois)
			ajouter_boite(provisoire,"Panneau",Vector3(1.66,.48,.11),Vector3(0,1.6,.11),bois)
		var etiquette := Label3D.new()
		etiquette.text = nom if nom == "Puits" else nom + " · provisoire"
		etiquette.font_size = 38
		etiquette.pixel_size = .009
		etiquette.position = Vector3(0,2.95 if nom == "Puits" else 1.6,.22)
		etiquette.billboard = BaseMaterial3D.BILLBOARD_ENABLED if nom == "Puits" else BaseMaterial3D.BILLBOARD_DISABLED
		provisoire.add_child(etiquette)
		for valeur in [["Arrival",Vector3(0,0,2.12)],["Entrance",Vector3(0,0,1.18)],["Waiting",Vector3(1,0,2.42)]]:
			var marque := Marker3D.new()
			marque.name = valeur[0]
			marque.position = valeur[1]
			provisoire.add_child(marque)
		destinations[nom] = provisoire.get_node("Arrival")
		ajouter_fermeture(provisoire,Vector3(0,3.48,.3))
		return
	var groupe: Node3D = BATIMENTS_V2[nom].instantiate()
	groupe.name = nom
	groupe.position = batiments[nom]["pos"]
	groupe.rotation.y = -.15 if nom == "Maison" else .10
	add_child(groupe)
	destinations[nom] = groupe.find_child("Arrival",true,false)
	ajouter_fermeture(groupe,Vector3(0,3.73,1.6))


func ajouter_fermeture(groupe: Node3D, position: Vector3) -> void:
	var fermeture := Label3D.new()
	fermeture.name = "MarqueFermeture"
	fermeture.text = "FERMÉ"
	fermeture.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	fermeture.modulate = Color("#ffc0a0")
	fermeture.font_size = 46
	fermeture.pixel_size = 0.014
	fermeture.position = position
	fermeture.visible = false
	groupe.add_child(fermeture)


func point_dans(lieu: String) -> Vector3:
	var ancre: Node3D = destinations.get(lieu)
	if not is_instance_valid(ancre):
		push_warning("Aucune ancre pour " + lieu)
		return Vector3.INF
	var p := ancre.global_position + Vector3(rng.randf_range(-.58,.58),0,rng.randf_range(.18,.58))
	p.y = terrain.hauteur_marche(p.x,p.z)
	return p


func creer_eclairage() -> void:
	var ciel := ProceduralSkyMaterial.new()
	ciel.sky_top_color = Color("#699fbd")
	ciel.sky_horizon_color = Color("#e5d5ac")
	ciel.ground_horizon_color = Color("#c7b888")
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	env.sky.sky_material = ciel
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#e6e2cc")
	env.ambient_light_energy = .42
	env.fog_enabled = true
	env.fog_light_color = Color("#c4c7a3")
	env.fog_density = .0035
	var monde := WorldEnvironment.new()
	monde.environment = env
	add_child(monde)
	var soleil := DirectionalLight3D.new()
	soleil.rotation_degrees = Vector3(-46,-28,0)
	soleil.light_color = Color("#fff0d2")
	soleil.light_energy = .82
	soleil.shadow_enabled = true
	soleil.directional_shadow_max_distance = 45
	soleil.shadow_blur = 1.4
	add_child(soleil)


func creer_habitant(h: PresentationState.Habitant) -> void:
	super.creer_habitant(h)
	if h.id != ID_MARA:
		return
	var visuel: VisuelHabitant = visuels[h.id]
	for enfant in visuel.personnage.get_children():
		if enfant is MeshInstance3D and enfant != visuel.anneau:
			enfant.hide()
		elif enfant is Label3D:
			enfant.position.y = 2.2
	modele_mara = MARA.instantiate() as Node3D
	modele_mara.name = "MaraV2"
	visuel.personnage.add_child(modele_mara)
	animation_mara = modele_mara.find_children("*", "AnimationPlayer", true, false)[0]
	for clip in ["Idle", "Walk"]:
		animation_mara.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	animation_mara.play("Idle")
	var badge := Label3D.new()
	badge.name = "EtatSIR"
	badge.position.y = 2.48
	badge.pixel_size = 0.009
	badge.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	visuel.personnage.add_child(badge)
	actualiser_badge(h)


func actualiser_visuel(id: String, type_evt: String) -> void:
	if type_evt == "deplacement":
		var visuel: VisuelHabitant = visuels[id]
		var arrivee := point_dans(habitants[id].lieu)
		var trajet := navigation.trajet(visuel.pos,arrivee) if arrivee.is_finite() else PackedVector3Array()
		routes.erase(id)
		visuel.cible = visuel.pos
		if not trajet.is_empty():
			routes[id] = trajet
		return
	super.actualiser_visuel(id, type_evt)
	if id == ID_MARA and type_evt in ["contamination", "guerison"]:
		actualiser_badge(habitants[id])


func appliquer_evenements(t: int, evenements: Array) -> void:
	super.appliquer_evenements(t,evenements)
	var mara: PresentationState.Habitant = habitants.get(ID_MARA)
	if mara != null and conv_tour.any(func(c: Dictionary) -> bool: return c.get("b") == mara.nom or c.get("a") == mara.nom):
		dialogue_restant = 1.15


func redemarrer() -> void:
	routes.clear()
	dialogue_restant = 0
	super.redemarrer()


func actualiser_badge(h: PresentationState.Habitant) -> void:
	var badge: Label3D = visuels[h.id].personnage.get_node("EtatSIR")
	badge.text = h.etat
	badge.modulate = COULEURS[h.etat].lightened(0.35)


func creer_camera() -> void:
	super.creer_camera()
	camera.projection = Camera3D.PROJECTION_PERSPECTIVE
	camera.fov = 52
	controle_camera.camera = camera
	controle_camera.terrain = terrain
	controle_camera.choisir(0)
	controle_camera.actualiser(1.0)
	inspection = CanvasLayer.new()
	add_child(inspection)
	var groupe := VBoxContainer.new()
	inspection.add_child(groupe)
	groupe.position = Vector2(12, 0)
	groupe.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
	groupe.offset_top = -53
	groupe.offset_left = 12
	groupe.mouse_filter = Control.MOUSE_FILTER_IGNORE
	statut_zone = Label.new()
	groupe.add_child(statut_zone)
	var aide := Label.new()
	aide.text = "F1–F4 · Caméra   M · Mara   H · Interface   Clic droit · Orbite   Molette · Zoom"
	groupe.add_child(aide)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_M and visuels.has(ID_MARA):
			selection = ID_MARA
			actualiser_details()
			return
		if event.keycode == KEY_H:
			masquer_interface(interface.visible)
			return
	if not controle_camera.traiter(event):
		super._unhandled_input(event)


func masquer_interface(masquer: bool) -> void:
	interface.visible = not masquer
	inspection.visible = not masquer
	if is_instance_valid(tableau):
		tableau.visible = not masquer


func cible_suivie() -> Node3D:
	var visuel: VisuelHabitant = visuels.get(ID_MARA)
	return visuel.personnage if visuel != null else null


func _process(delta: float) -> void:
	if not en_pause or validation:
		for id in routes.keys():
			var visuel: VisuelHabitant = visuels[id]
			if not visuel.pos.is_equal_approx(visuel.cible):
				continue
			var route: PackedVector3Array = routes[id]
			visuel.cible = route[0]
			route.remove_at(0)
			if route.is_empty():
				routes.erase(id)
			else:
				routes[id] = route
	super._process(delta)
	var mara: VisuelHabitant = visuels.get(ID_MARA)
	if not get_viewport().gui_get_focus_owner() is LineEdit:
		controle_camera.deplacer(delta)
	controle_camera.actualiser(delta,cible_suivie())
	texte_stats += delta
	if texte_stats > .3:
		texte_stats = 0
		statut_zone.text = "%s · %s · %s · %d i/s · %.1f ms · %d appels · %d objets" % [
			mode_zone, controle_camera.MODES[controle_camera.mode],
			("connecté" if flux.connecte else "hors ligne"),
			Engine.get_frames_per_second(), 1000.0/maxf(1.0,Engine.get_frames_per_second()),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME)]
	if mara == null:
		return
	if en_pause:
		animation_mara.speed_scale = 0.0
		return
	dialogue_restant = maxf(0.0,dialogue_restant-delta)
	var direction := mara.cible - mara.pos
	direction.y = 0
	var mobile := direction.length_squared() > 0.006 or routes.has(ID_MARA)
	if direction.length_squared() > .006:
		modele_mara.rotation.y = lerp_angle(modele_mara.rotation.y,atan2(direction.x,direction.z),minf(delta*8,1))
	var clip := "Walk" if mobile else ("Talk" if dialogue_restant > 0.0 else "Idle")
	if animation_mara.current_animation != clip:
		animation_mara.play(clip,.14)
	animation_mara.speed_scale = 1.13 if mobile else 1.0
