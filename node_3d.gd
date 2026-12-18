
extends Node3D

# ============================================================
# YUBABA'S TOWN - Village 3D
# Compatible avec Godot 4.x
# Communication avec le backend Python par TCP / JSON
# ============================================================

const EventStream = preload("res://godot/core/event_stream.gd")
const TurnController = preload("res://godot/core/turn_controller.gd")
const PresentationState = preload("res://godot/core/presentation_state.gd")

signal evenement_applique(evenement: Dictionary)
signal lecture_reinitialisee

const COULEURS := {
	"S": Color("#4caf50"),
	"I": Color("#d62828"),
	"R": Color("#3a86ff")
}

const ETATS := {
	"S": "Sain",
	"I": "Infecté",
	"R": "Guéri"
}

const COULEUR_RUMEUR := Color("#ff9500")
const SOL_TAILLE := 34.0
const MAX_CONVERSATIONS_AFFICHEES := 300

# Les positions utilisent X et Z : Y représente la hauteur.
# Chaque bâtiment possède une position et une taille en 3D.
var batiments := {
	"Marché": {
		"pos": Vector3(-10, 0, -7),
		"taille": Vector3(6, 3.5, 5),
		"couleur": Color("#e0a458")
	},
	"École": {
		"pos": Vector3(0, 0, -7),
		"taille": Vector3(5.5, 3.5, 5),
		"couleur": Color("#7fb7be")
	},
	"Atelier": {
		"pos": Vector3(10, 0, -7),
		"taille": Vector3(5.5, 3.5, 5),
		"couleur": Color("#b08968")
	},
	"Dispensaire": {
		"pos": Vector3(10, 0, 6),
		"taille": Vector3(6, 3.5, 5),
		"couleur": Color("#f4f1de")
	},
	"Puits": {
		"pos": Vector3(-10, 0, 6),
		"taille": Vector3(3, 1.4, 3),
		"couleur": Color("#6c91bf")
	},
	"Maison": {
		"pos": Vector3(0, 0, 6),
		"taille": Vector3(5.5, 3.5, 5),
		"couleur": Color("#d9c5b2")
	}
}

class VisuelHabitant extends RefCounted:
	var pos := Vector3.ZERO
	var cible := Vector3.ZERO
	var personnage: Node3D
	var corps: MeshInstance3D
	var anneau: MeshInstance3D

var flux := EventStream.new()
var lecture := TurnController.new()
var presentation := PresentationState.new()
var visuels: Dictionary = {}
var materiaux_sante: Dictionary = {}
var validation := false
var debut_validation := 0
var applications := 0
var comptes_types: Dictionary = {}
var selection := ""

# Accès maintenus pour le tableau de bord et les outils de validation.
var habitants: Dictionary:
	get: return presentation.habitants
var rag_par_habitant: Dictionary:
	get: return presentation.rag_par_habitant
var annonce: String:
	get: return presentation.annonce
var evenements_par_tour: Dictionary:
	get: return lecture.evenements_par_tour
var tours_appliques: Dictionary:
	get: return lecture.tours_appliques
var fin_run: Dictionary:
	get: return lecture.fin_run
var tour: int:
	get: return lecture.tour
	set(valeur): lecture.tour = valeur
var tour_max: int:
	get: return lecture.tour_max
var en_pause: bool:
	get: return lecture.en_pause
var run_filtre: String:
	get: return flux.run_filtre
	set(valeur): flux.run_filtre = valeur
var run_actif: String:
	get: return flux.run_actif
	set(valeur): flux.run_actif = valeur
var ids_recus: Dictionary:
	get: return flux.ids_recus
var conv_tour: Array[Dictionary]:
	get: return presentation.conversations
var historique_conversations: Array[Dictionary]:
	get: return presentation.historique_conversations
var lieux_fermes: Dictionary:
	get: return presentation.lieux.lieux_fermes

# -------------------- Interface ------------------------------

var tableau: CanvasLayer
var interface: CanvasLayer
var label_statistiques: Label
var panneau_etat: Panel
var label_reseau: Label
var label_commandes: Label
var label_annonce: Label
var label_conversations: Label
var panneau_conversations: PanelContainer
var corps_conversations: VBoxContainer
var liste_conversations: ItemList
var bouton_conversations: Button
var bouton_reduire_conversations: Button
var conversations_ouvertes := true
var conversations_reduites := false
var conversations_affichees := -1
var panneau_details: PanelContainer
var label_details: Label
var bouton_pause: Button

# -------------------- Caméra ---------------------------------

var camera: Camera3D


func _init() -> void:
	flux.evenement_recu.connect(enregistrer_evenement)
	presentation.habitant_modifie.connect(actualiser_visuel)
	presentation.lieu_modifie.connect(actualiser_fermeture)


func _ready() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument == "--validation":
			validation = true
		elif argument.begins_with("--run-id="):
			run_filtre = argument.trim_prefix("--run-id=")
	debut_validation = Time.get_ticks_msec()
	if validation and run_filtre.is_empty():
		push_error("VALIDATION: --run-id requis")
		get_tree().quit(1)
		return

	creer_village()
	creer_camera()
	creer_eclairage()
	creer_interface()
	if not validation:
		tableau = preload("res://tableau_bord.gd").new()
		tableau.village = self
		evenement_applique.connect(tableau.recevoir)
		lecture_reinitialisee.connect(tableau.effacer)
		add_child(tableau)

	connecter_flux()


# ============================================================
# CRÉATION DU VILLAGE
# ============================================================

func creer_village() -> void:
	# Un socle vert profond donne au village une silhouette de diorama.
	var terrain := MeshInstance3D.new()
	terrain.name = "Terrain"
	var sol := PlaneMesh.new()
	sol.size = Vector2(SOL_TAILLE, SOL_TAILLE)
	terrain.mesh = sol
	terrain.position.y = -0.18
	terrain.material_override = materiau(Color("#879b58"), 1.0)
	add_child(terrain)

	# Chemins en pierre claire et place pav?e au centre.
	creer_route(Vector3(0, -0.075, 0), Vector3(29, 0.08, 2.5), Color("#b9a17d"))
	creer_route(Vector3(0, -0.07, 0), Vector3(2.5, 0.08, 29), Color("#b9a17d"))
	creer_route(Vector3(0, -0.025, 0), Vector3(7.2, 0.08, 7.2), Color("#c8b18b"))

	for nom in batiments:
		creer_batiment(nom)

	creer_paysage()


func materiau(couleur: Color, rugosite: float = 0.85, emission: Color = Color.BLACK) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = couleur
	mat.roughness = rugosite
	if emission != Color.BLACK:
		mat.emission_enabled = true
		mat.emission = emission
		mat.emission_energy_multiplier = 0.45
	return mat


func ajouter_boite(parent: Node3D, nom: String, taille: Vector3, position_locale: Vector3, mat: Material, rotation_locale: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var element := MeshInstance3D.new()
	element.name = nom
	var mesh := BoxMesh.new()
	mesh.size = taille
	element.mesh = mesh
	element.position = position_locale
	element.rotation_degrees = rotation_locale
	element.material_override = mat
	parent.add_child(element)
	return element


func creer_route(centre: Vector3, taille: Vector3, couleur: Color) -> void:
	var route := MeshInstance3D.new()
	route.name = "Chemin"
	var boite := BoxMesh.new()
	boite.size = taille
	route.mesh = boite
	route.position = centre
	route.material_override = materiau(couleur, 1.0)
	add_child(route)


func creer_batiment(nom: String) -> void:
	var donnees: Dictionary = batiments[nom]
	var origine: Vector3 = donnees["pos"]
	var taille: Vector3 = donnees["taille"]
	var couleur: Color = donnees["couleur"]
	var groupe := Node3D.new()
	groupe.name = nom
	groupe.position = origine
	add_child(groupe)

	# Marqueur 3D de fermeture, activé par les événements "mesure".
	var marque_fermeture := Label3D.new()
	marque_fermeture.name = "MarqueFermeture"
	marque_fermeture.text = "FERMÉ"
	marque_fermeture.position = Vector3(0, taille.y + 1.65, taille.z / 2.0 + 0.35)
	marque_fermeture.font_size = 44
	marque_fermeture.pixel_size = 0.012
	marque_fermeture.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	marque_fermeture.modulate = Color("#ff5b5b")
	marque_fermeture.visible = false
	groupe.add_child(marque_fermeture)

	# Socle en pierre, murs chauds et poutres apparentes.
	ajouter_boite(groupe, "Fondations", Vector3(taille.x + 0.38, 0.32, taille.z + 0.38), Vector3(0, 0.16, 0), materiau(Color("#77634d")))
	ajouter_boite(groupe, "Facade", taille, Vector3(0, taille.y / 2.0 + 0.3, 0), materiau(couleur))
	var bois := materiau(Color("#493126"))
	for x in [-taille.x / 2.0 + 0.18, taille.x / 2.0 - 0.18]:
		ajouter_boite(groupe, "Poutre", Vector3(0.22, taille.y, 0.2), Vector3(x, taille.y / 2.0 + 0.3, taille.z / 2.0 + 0.025), bois)
	ajouter_boite(groupe, "Linteau", Vector3(taille.x + 0.12, 0.2, 0.22), Vector3(0, taille.y + 0.35, taille.z / 2.0 + 0.025), bois)

	# Deux pans de toit inclin?s, avec une fa?ti?re et des d?bords visibles.
	var couleur_toit := Color("#d9824b") if nom != "Dispensaire" else Color("#c96d4b")
	var mat_toit := materiau(couleur_toit)
	var demi_profondeur := (taille.z + 0.9) * 0.52
	var demi_largeur := (taille.x + 0.7) * 0.5
	var pente := 34.0
	var hauteur_toit := taille.y + 0.72
	ajouter_boite(groupe, "Toit gauche", Vector3(taille.x + 1.05, 0.34, demi_profondeur * 1.62), Vector3(0, hauteur_toit + 0.45, -demi_profondeur * 0.35), mat_toit, Vector3(-pente, 0, 0))
	ajouter_boite(groupe, "Toit droit", Vector3(taille.x + 1.05, 0.34, demi_profondeur * 1.62), Vector3(0, hauteur_toit + 0.45, demi_profondeur * 0.35), mat_toit, Vector3(pente, 0, 0))
	ajouter_boite(groupe, "Faitiere", Vector3(taille.x + 1.0, 0.22, 0.24), Vector3(0, hauteur_toit + 1.0, 0), materiau(couleur_toit.lightened(0.12)))

	# Porte, fen?tres lumineuses et encadrements.
	var porte_y := 0.3 + 0.82
	ajouter_boite(groupe, "Porte", Vector3(0.9, 1.64, 0.12), Vector3(0, porte_y, taille.z / 2.0 + 0.16), materiau(Color("#573b32")))
	ajouter_boite(groupe, "Poignee", Vector3(0.08, 0.08, 0.08), Vector3(0.27, porte_y, taille.z / 2.0 + 0.24), materiau(Color("#edc56d", 0.4), 0.35))
	var fenetre_mat := materiau(Color("#ffd88a"), 0.35, Color("#ffbd5a"))
	var fenetre_largeur := minf(0.82, taille.x * 0.19)
	for x in [-taille.x * 0.29, taille.x * 0.29]:
		ajouter_boite(groupe, "Volet", Vector3(fenetre_largeur + 0.16, 0.92, 0.12), Vector3(x, 2.15, taille.z / 2.0 + 0.1), bois)
		ajouter_boite(groupe, "Fenetre", Vector3(fenetre_largeur, 0.72, 0.1), Vector3(x, 2.18, taille.z / 2.0 + 0.18), fenetre_mat)
		ajouter_boite(groupe, "Croisee", Vector3(0.07, 0.74, 0.08), Vector3(x, 2.18, taille.z / 2.0 + 0.24), bois)
		ajouter_boite(groupe, "Appui", Vector3(fenetre_largeur + 0.3, 0.12, 0.22), Vector3(x, 1.68, taille.z / 2.0 + 0.2), bois)

	# Auvent ray? du march? et enseigne suspendue.
	if nom == "Marché":
		var auvent := ajouter_boite(groupe, "Auvent", Vector3(taille.x + 0.2, 0.16, 1.25), Vector3(0, 2.8, taille.z / 2.0 + 0.55), materiau(Color("#b94d42")), Vector3(-8, 0, 0))
		ajouter_boite(groupe, "Enseigne", Vector3(2.8, 0.62, 0.15), Vector3(0, taille.y + 0.55, taille.z / 2.0 + 0.3), materiau(Color("#f0d596")))

	var enseigne := Label3D.new()
	enseigne.name = "EnseigneTexte"
	enseigne.text = nom
	enseigne.position = Vector3(0, taille.y + 1.15, 0)
	enseigne.font_size = 48
	enseigne.pixel_size = 0.012
	enseigne.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	enseigne.modulate = Color("#fff1d0")
	groupe.add_child(enseigne)

	if nom == "Puits":
		creer_puits(groupe)


func creer_puits(parent: Node3D) -> void:
	var pierre := materiau(Color("#8c8170"))
	var eau_mat := materiau(Color("#45b7c5"), 0.22, Color("#1d7182"))
	var margelle := MeshInstance3D.new()
	var anneau := CylinderMesh.new()
	anneau.top_radius = 0.9
	anneau.bottom_radius = 1.0
	anneau.height = 0.72
	margelle.mesh = anneau
	margelle.position.y = 0.55
	margelle.material_override = pierre
	parent.add_child(margelle)
	var eau := MeshInstance3D.new()
	var disque := CylinderMesh.new()
	disque.top_radius = 0.68
	disque.bottom_radius = 0.68
	disque.height = 0.08
	eau.mesh = disque
	eau.position.y = 0.94
	eau.material_override = eau_mat
	parent.add_child(eau)
	for x in [-0.76, 0.76]:
		ajouter_boite(parent, "Poteau du puits", Vector3(0.16, 2.1, 0.16), Vector3(x, 1.45, 0), materiau(Color("#583d30")))
	ajouter_boite(parent, "Toit du puits", Vector3(2.2, 0.2, 1.7), Vector3(0, 2.55, 0), materiau(Color("#934f3d")))


func creer_arbre(position_arbre: Vector3, echelle: float = 1.0) -> void:
	var arbre := Node3D.new()
	arbre.name = "Arbre"
	arbre.position = position_arbre
	arbre.scale = Vector3.ONE * echelle
	add_child(arbre)
	var tronc := MeshInstance3D.new()
	var cylindre := CylinderMesh.new()
	cylindre.top_radius = 0.2
	cylindre.bottom_radius = 0.32
	cylindre.height = 2.0
	tronc.mesh = cylindre
	tronc.position.y = 1.0
	tronc.material_override = materiau(Color("#684a38"))
	arbre.add_child(tronc)
	var feuillage := materiau(Color("#477653"))
	for info in [[Vector3(0, 2.5, 0), 1.1], [Vector3(-0.55, 3.1, 0.15), 0.78], [Vector3(0.55, 3.05, -0.12), 0.82]]:
		var boule := MeshInstance3D.new()
		var sphere := SphereMesh.new()
		sphere.radius = info[1]
		sphere.height = info[1] * 1.8
		boule.mesh = sphere
		boule.position = info[0]
		boule.material_override = feuillage
		arbre.add_child(boule)


func creer_lanterne(position_lanterne: Vector3) -> void:
	var lanterne := Node3D.new()
	lanterne.name = "Lanterne"
	lanterne.position = position_lanterne
	add_child(lanterne)
	ajouter_boite(lanterne, "Pied", Vector3(0.12, 1.7, 0.12), Vector3(0, 0.85, 0), materiau(Color("#473b35")))
	ajouter_boite(lanterne, "Lumiere", Vector3(0.48, 0.58, 0.48), Vector3(0, 1.85, 0), materiau(Color("#ffe0a0"), 0.3, Color("#ffae54")))
	ajouter_boite(lanterne, "Chapeau", Vector3(0.66, 0.12, 0.66), Vector3(0, 2.2, 0), materiau(Color("#4c4038")))
	var lumiere := OmniLight3D.new()
	lumiere.position.y = 1.85
	lumiere.light_color = Color("#ffbf75")
	lumiere.light_energy = 0.65
	lumiere.omni_range = 5.0
	lanterne.add_child(lumiere)


func creer_paysage() -> void:
	for point in [Vector3(-15, 0, -13), Vector3(-15, 0, 0), Vector3(-15, 0, 13), Vector3(15, 0, -13), Vector3(15, 0, 0), Vector3(15, 0, 13), Vector3(-7, 0, 14), Vector3(7, 0, 14), Vector3(-7, 0, -14), Vector3(7, 0, -14)]:
		creer_arbre(point, randf_range(0.82, 1.18))
	for point in [Vector3(-3.2, 0, -1.8), Vector3(3.2, 0, -1.8), Vector3(-3.2, 0, 1.8), Vector3(3.2, 0, 1.8)]:
		creer_lanterne(point)


# ============================================================
# CAMÉRA ET ÉCLAIRAGE
# ============================================================

func creer_camera() -> void:
	camera = Camera3D.new()
	camera.name = "CameraVillage"
	add_child(camera)

	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 38.0
	camera.position = Vector3(0, 25, 27)
	camera.look_at(Vector3.ZERO, Vector3.UP)
	camera.current = true


func creer_eclairage() -> void:
	var soleil := DirectionalLight3D.new()
	soleil.name = "Soleil"
	soleil.rotation_degrees = Vector3(-48, -30, 0)
	soleil.light_energy = 1.15
	soleil.shadow_enabled = true
	soleil.directional_shadow_max_distance = 45.0
	add_child(soleil)

	var environnement := WorldEnvironment.new()
	var env := Environment.new()

	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#253740")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#f0cba0")
	env.ambient_light_energy = 0.72
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.05
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.12

	environnement.environment = env
	add_child(environnement)


# ============================================================
# CONNEXION AU BACKEND PYTHON
# ============================================================

func ajouter_evenement(ligne: String) -> void:
	flux.ajouter_ligne(ligne)


func enregistrer_evenement(e: Dictionary) -> void:
	var t := int(e["tour"])
	if not lecture.enregistrer(e):
		return
	flux.confirmer(e)
	if e["type"] == "run_fin":
		for cle in ["comptes", "SIR", "sir"]:
			if e.has(cle):
				e[cle] = PresentationState.normaliser_sir(e[cle])
	elif lecture.tours_appliques.has(t):
		appliquer_evenements(t, [e])
	elif e.has("schema_version"):
		e["_reception_usec"] = Time.get_ticks_usec()
		var produit := unix_utc(e["processed_at"])
		var reception := Time.get_unix_time_from_system()
		if produit >= 0.0 and reception >= produit:
			delais_reception_ms += (reception - produit) * 1000.0
			receptions_mesurees += 1


func tour_disponible(t: int) -> bool:
	return lecture.disponible(t)


func compter_sir() -> Dictionary:
	return presentation.compter_sir()

var delais_reception_ms := 0.0
var receptions_mesurees := 0
var delais_application_ms := 0.0
var applications_mesurees := 0

func unix_utc(date: String) -> float:
	if not date.ends_with("+00:00") and not date.ends_with("Z"):
		return -1.0
	var valeur := date.trim_suffix("+00:00").trim_suffix("Z")
	var parties := valeur.split(".", true, 1)
	if parties[0].length() != 19 or parties[0][10] != "T":
		return -1.0
	var fraction := 0.0
	if parties.size() == 2:
		if not parties[1].is_valid_int():
			return -1.0
		fraction = float("0." + parties[1])
	return float(Time.get_unix_time_from_datetime_string(parties[0])) + fraction

func preuve_application(e: Dictionary, t: int) -> void:
	if e.has("_reception_usec"):
		delais_application_ms += (Time.get_ticks_usec() - int(e["_reception_usec"])) / 1000.0
		applications_mesurees += 1
		e.erase("_reception_usec")
	applications += 1
	var type_evt := str(e.get("type", ""))
	comptes_types[type_evt] = int(comptes_types.get(type_evt, 0)) + 1
	if validation:
		print("VALIDATION_APPLIQUE " + JSON.stringify({"event_id": e.get("event_id", "ancien"),
			"run_id": run_actif, "type": type_evt, "tour": t, "sequence": e.get("sequence", -1),
			"habitant": e.get("habitant", ""), "SIR": compter_sir()}))


func verifier_fin_validation() -> void:
	if not validation:
		return
	if Time.get_ticks_msec() - debut_validation >= 40000:
		push_error("VALIDATION_TIMEOUT run=%s tour=%d appliques=%d" % [run_filtre, tour, applications])
		get_tree().quit(1)
		return
	if not lecture.fin_disponible() or tour < tour_max:
		return
	var dernier := int(fin_run["tour"])
	var final_sir := PresentationState.normaliser_sir(fin_run.get("comptes", fin_run.get("SIR", fin_run.get("sir", {}))))
	var sir_correct := final_sir == compter_sir()

	if not sir_correct:
		push_error("VALIDATION: SIR final different ou absent: attendu=%s obtenu=%s" % [final_sir, compter_sir()])
		get_tree().quit(1)
		return
	preuve_application(fin_run, dernier)
	print("VALIDATION_OK " + JSON.stringify({"run_id": run_actif,
		"appliques": applications, "types": comptes_types, "SIR": compter_sir()}))
	validation = false
	get_tree().quit(0)


func changer_run(id: String) -> void:
	flux.run_filtre = id
	vider()
	lecture.en_pause = false
	if is_instance_valid(bouton_pause):
		bouton_pause.text = "Pause"
	flux.connecter()


func vider() -> void:
	flux.vider()
	lecture.vider()
	delais_reception_ms = 0.0
	receptions_mesurees = 0
	delais_application_ms = 0.0
	applications_mesurees = 0
	redemarrer()
	if is_instance_valid(tableau):
		tableau.actualiser_delais()

# ============================================================
# HABITANTS ET DÉPLACEMENTS
# ============================================================

func point_dans(lieu: String) -> Vector3:
	if not batiments.has(lieu):
		lieu = "Maison"

	var centre: Vector3 = batiments[lieu]["pos"]
	var taille: Vector3 = batiments[lieu]["taille"]

	return Vector3(
		centre.x + randf_range(-taille.x * 0.35, taille.x * 0.35),
		0.12,
		centre.z + taille.z / 2.0 + randf_range(1.0, 2.0)
	)


func creer_habitant(h: PresentationState.Habitant) -> void:
	var visuel := VisuelHabitant.new()
	visuel.pos = point_dans(h.lieu)
	visuel.cible = visuel.pos

	# Personnage construit avec des formes simples.
	var personnage := Node3D.new()
	personnage.name = "Habitant_" + h.nom
	add_child(personnage)
	visuel.personnage = personnage

	# Corps
	var corps := MeshInstance3D.new()
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.28
	capsule.height = 1.25
	corps.mesh = capsule
	corps.position.y = 0.72

	corps.material_override = materiau_sante(h.etat)
	visuel.corps = corps
	personnage.add_child(corps)

	# Tête
	var tete := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.22
	sphere.height = 0.44
	tete.mesh = sphere
	tete.position.y = 1.48

	var mat_tete := StandardMaterial3D.new()
	mat_tete.albedo_color = Color("#efc7a5")
	tete.material_override = mat_tete
	personnage.add_child(tete)

	# Nom affiché au-dessus du personnage
	var nom_3d := Label3D.new()
	nom_3d.text = h.nom
	nom_3d.position.y = 2.0
	nom_3d.font_size = 32
	nom_3d.pixel_size = 0.008
	nom_3d.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	nom_3d.modulate = Color("#202020")
	personnage.add_child(nom_3d)

	# Anneau orange : croyance de contamination du puits.
	var anneau := MeshInstance3D.new()
	anneau.name = "AnneauRumeur"

	var tore := TorusMesh.new()
	tore.inner_radius = 0.36
	tore.outer_radius = 0.46
	anneau.mesh = tore
	anneau.position.y = 0.08
	anneau.rotation_degrees.x = 90

	var mat_anneau := StandardMaterial3D.new()
	mat_anneau.albedo_color = COULEUR_RUMEUR
	mat_anneau.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	anneau.material_override = mat_anneau
	anneau.visible = h.croyance_puits > 0.5

	personnage.add_child(anneau)

	visuel.anneau = anneau
	personnage.position = visuel.pos
	visuels[h.id] = visuel


func materiau_sante(etat: String) -> Material:
	if not materiaux_sante.has(etat):
		materiaux_sante[etat] = materiau(COULEURS[etat], 0.8)
	return materiaux_sante[etat]


func actualiser_visuel(id: String, type_evt: String) -> void:
	var h: PresentationState.Habitant = habitants[id]
	if type_evt == "init":
		creer_habitant(h)
		return
	var visuel: VisuelHabitant = visuels[id]
	match type_evt:
		"deplacement":
			visuel.cible = point_dans(h.lieu)
		"contamination", "guerison":
			visuel.corps.material_override = materiau_sante(h.etat)
		"croyance":
			visuel.anneau.visible = h.croyance_puits > 0.5


func appliquer_tour(t: int) -> void:
	var evenements := lecture.prendre(t)
	if not evenements.is_empty():
		appliquer_evenements(t, evenements)


func appliquer_evenements(t: int, evenements: Array) -> void:
	if t > 0:
		presentation.conversations.clear()
	for evenement in evenements:
		if presentation.appliquer(evenement, t):
			evenement_applique.emit(evenement)
			preuve_application(evenement, t)
	if is_instance_valid(tableau):
		tableau.actualiser_delais()

func actualiser_fermeture(lieu: String) -> void:
	if not batiments.has(lieu):
		return

	var groupe := get_node_or_null(lieu)
	if not is_instance_valid(groupe):
		return

	var marque := groupe.get_node_or_null("MarqueFermeture")
	if marque is Label3D:
		marque.visible = lieux_fermes.has(lieu)


func redemarrer() -> void:
	for visuel in visuels.values():
		if is_instance_valid(visuel.personnage):
			visuel.personnage.queue_free()

	visuels.clear()
	presentation.vider()
	lecture.rembobiner()
	applications = 0
	comptes_types.clear()
	selection = ""

	for nom_lieu in batiments.keys():
		actualiser_fermeture(str(nom_lieu))

	lecture_reinitialisee.emit()
	actualiser_details()

# ============================================================
# INTERFACE UTILISATEUR
# ============================================================

func creer_interface() -> void:
	interface = CanvasLayer.new()
	interface.name = "Interface"
	add_child(interface)

	panneau_etat = Panel.new()
	panneau_etat.position = Vector2(12, 12)
	panneau_etat.size = Vector2(334, 154)
	panneau_etat.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var fond_etat := StyleBoxFlat.new()
	fond_etat.bg_color = Color("#15232b")
	fond_etat.border_color = Color("#344752")
	fond_etat.set_border_width_all(1)
	fond_etat.set_corner_radius_all(12)
	panneau_etat.add_theme_stylebox_override("panel", fond_etat)
	interface.add_child(panneau_etat)

	label_statistiques = Label.new()
	label_statistiques.position = Vector2(24, 20)
	label_statistiques.add_theme_font_size_override("font_size", 15)
	label_statistiques.add_theme_color_override(
		"font_color", Color("#f2f5f8")
	)
	interface.add_child(label_statistiques)

	label_reseau = Label.new()
	label_reseau.position = Vector2(24, 93)
	label_reseau.add_theme_font_size_override("font_size", 13)
	label_reseau.add_theme_color_override(
		"font_color", Color("#88d8b7")
	)
	interface.add_child(label_reseau)

	label_commandes = Label.new()
	label_commandes.position = Vector2(24, 114)
	label_commandes.text = "Espace : pause · R : rejeu · Clic : fiche"
	label_commandes.add_theme_font_size_override("font_size", 12)
	label_commandes.add_theme_color_override(
		"font_color", Color("#acbdb9")
	)
	interface.add_child(label_commandes)

	label_annonce = Label.new()
	label_annonce.position = Vector2(24, 172)
	label_annonce.add_theme_font_size_override("font_size", 14)
	label_annonce.add_theme_color_override("font_color", Color("#f6d08b"))
	label_annonce.add_theme_color_override("font_outline_color", Color("#15232b"))
	label_annonce.add_theme_constant_override("outline_size", 5)
	label_annonce.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	interface.add_child(label_annonce)

	bouton_conversations = Button.new()
	bouton_conversations.text = "Conversations (0)"
	bouton_conversations.position = Vector2(12, 196)
	bouton_conversations.tooltip_text = "Afficher ou masquer les conversations"
	bouton_conversations.pressed.connect(basculer_conversations)
	interface.add_child(bouton_conversations)

	panneau_conversations = PanelContainer.new()
	panneau_conversations.position = Vector2(12, 230)
	panneau_conversations.size = Vector2(334, 300)
	interface.add_child(panneau_conversations)

	var boite_conversations := VBoxContainer.new()
	boite_conversations.add_theme_constant_override("separation", 6)
	panneau_conversations.add_child(boite_conversations)

	var entete_conversations := HBoxContainer.new()
	var titre_conversations := Label.new()
	titre_conversations.text = "Échanges entre habitants"
	titre_conversations.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	titre_conversations.add_theme_color_override("font_color", Color("#d8c9f3"))
	entete_conversations.add_child(titre_conversations)
	bouton_reduire_conversations = Button.new()
	bouton_reduire_conversations.text = "–"
	bouton_reduire_conversations.tooltip_text = "Réduire le panneau"
	bouton_reduire_conversations.pressed.connect(basculer_corps_conversations)
	entete_conversations.add_child(bouton_reduire_conversations)
	boite_conversations.add_child(entete_conversations)

	corps_conversations = VBoxContainer.new()
	corps_conversations.size_flags_vertical = Control.SIZE_EXPAND_FILL
	boite_conversations.add_child(corps_conversations)

	liste_conversations = ItemList.new()
	liste_conversations.custom_minimum_size = Vector2(0, 120)
	liste_conversations.size_flags_vertical = Control.SIZE_EXPAND_FILL
	liste_conversations.item_selected.connect(selectionner_conversation)
	corps_conversations.add_child(liste_conversations)

	label_conversations = Label.new()
	label_conversations.add_theme_font_size_override("font_size", 14)
	label_conversations.add_theme_color_override("font_color", Color("#d8c9f3"))
	label_conversations.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label_conversations.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var defilement_conversations := ScrollContainer.new()
	defilement_conversations.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	defilement_conversations.custom_minimum_size = Vector2(0, 110)
	defilement_conversations.add_child(label_conversations)
	corps_conversations.add_child(defilement_conversations)

	panneau_details = PanelContainer.new()
	panneau_details.position = Vector2(12, 230)
	panneau_details.size = Vector2(334, 300)
	panneau_details.visible = false
	interface.add_child(panneau_details)

	label_details = Label.new()
	label_details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label_details.add_theme_font_size_override("font_size", 14)
	label_details.custom_minimum_size = Vector2(300, 260)
	var defilement_details := ScrollContainer.new()
	defilement_details.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	panneau_details.add_child(defilement_details)
	label_details.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	defilement_details.add_child(label_details)

	bouton_pause = Button.new()
	bouton_pause.text = "Pause"
	bouton_pause.position = Vector2(24, 133)
	bouton_pause.pressed.connect(basculer_pause)
	interface.add_child(bouton_pause)


func basculer_pause() -> void:
	lecture.en_pause = not en_pause
	bouton_pause.text = "Reprendre" if en_pause else "Pause"


func basculer_conversations() -> void:
	conversations_ouvertes = not conversations_ouvertes
	panneau_conversations.visible = conversations_ouvertes and presentation.resoudre(selection).is_empty()


func basculer_corps_conversations() -> void:
	conversations_reduites = not conversations_reduites
	corps_conversations.visible = not conversations_reduites
	bouton_reduire_conversations.text = "+" if conversations_reduites else "–"


func selectionner_conversation(index: int) -> void:
	var historique := presentation.historique_conversations
	var debut := maxi(0, historique.size() - MAX_CONVERSATIONS_AFFICHEES)
	var vrai := debut + index
	if vrai < 0 or vrai >= historique.size():
		return
	afficher_conversation(historique[vrai])


func afficher_conversation(c: Dictionary) -> void:
	label_conversations.text = "Tour %s · %s\n%s : %s\n%s : %s" % [
		str(c.get("tour", 0)), str(c.get("lieu", "")),
		str(c.get("a", "")), str(c.get("texte", "")),
		str(c.get("b", "")), str(c.get("reponse", ""))
	]


func actualiser_conversations() -> void:
	if not is_instance_valid(liste_conversations):
		return
	var historique := presentation.historique_conversations
	bouton_conversations.text = "Conversations (%d)" % historique.size()
	if historique.size() == conversations_affichees:
		return
	conversations_affichees = historique.size()
	liste_conversations.clear()
	var debut := maxi(0, historique.size() - MAX_CONVERSATIONS_AFFICHEES)
	for i in range(debut, historique.size()):
		var c := historique[i]
		var libelle := "T%s · %s ↔ %s" % [
			str(c.get("tour", 0)), str(c.get("a", "")), str(c.get("b", ""))]
		if not str(c.get("lieu", "")).is_empty():
			libelle += " · %s" % str(c.get("lieu", ""))
		liste_conversations.add_item(libelle)
	if liste_conversations.item_count > 0:
		var dernier := liste_conversations.item_count - 1
		liste_conversations.select(dernier)
		selectionner_conversation(dernier)


func actualiser_details() -> void:
	if not is_instance_valid(panneau_details):
		return

	var id := presentation.resoudre(selection)
	if id.is_empty():
		panneau_details.visible = false
		panneau_conversations.visible = conversations_ouvertes
		return
	panneau_details.visible = true
	panneau_conversations.visible = false

	var h: PresentationState.Habitant = habitants[id]
	var dialogues := PackedStringArray()
	for conversation in conv_tour:
		if id != conversation["interlocuteur_id"] and id != conversation["auditeur_id"] and h.nom not in [conversation["a"], conversation["b"]]:
			continue
		if not conversation["texte"].is_empty():
			dialogues.append("%s : %s" % [conversation["a"], conversation["texte"]])
		if not conversation["reponse"].is_empty():
			dialogues.append("%s : %s" % [conversation["b"], conversation["reponse"]])

	label_details.text = (
		"%s\n" % h.nom
		+ "Rôle : %s\n" % h.role
		+ "Quartier : %s\n" % h.quartier
		+ "État : %s\n" % PresentationState.ETATS_SANITAIRES.get(h.etat_sanitaire, ETATS.get(h.etat, "Inconnu"))
		+ (h.transition_sanitaire + "\n" if not h.transition_sanitaire.is_empty() else "")
		+ "Lieu : %s\n\n" % h.lieu
		+ "Confiance dispensaire : %.2f\n" % h.confiance
		+ "Croyance contact : %.2f\n" % h.croyance_contact
		+ "Croyance puits : %.2f\n\n" % h.croyance_puits
		+ "Décision : %s\n" % h.regle
		+ h.detail
	)
	var decision: Dictionary = h.derniere_decision
	var objectif: Dictionary = decision.get("objectif_role", {})
	if not objectif.is_empty():
		label_details.text += "\nObjectif · %s\nMarché %s · Risque %.0f %% · Seuil de l’étal %.0f %%" % [
			objectif["nom"], "ouvert" if objectif["marche_ouvert"] else "fermé",
			100 * float(objectif["risque"]), 100 * float(objectif["seuil"])]
	if decision.has("niveau_laya"):
		label_details.text += "\nRoute %s · %s · %s" % [decision["niveau_laya"],
			decision["source_laya"], decision.get("modele_prevu", "")]
	if not dialogues.is_empty():
		label_details.text += "\n\nDialogues du tour\n" + "\n".join(dialogues)
	label_details.text += "\n\nSouvenirs :\n" + "\n".join(h.souvenirs)
	if rag_par_habitant.has(id):
		label_details.text += "\nRAG : " + JSON.stringify(rag_par_habitant[id])


func actualiser_interface() -> void:
	var sains := 0
	var infectes := 0
	var gueris := 0
	var rumeurs := 0

	for h in habitants.values():
		match h.etat:
			"S":
				sains += 1
			"I":
				infectes += 1
			"R":
				gueris += 1

		if h.croyance_puits > 0.5:
			rumeurs += 1

	label_statistiques.text = (
		"Tour %d / %d\n" % [tour, tour_max]
		+ "Sains : %d   Infectés : %d   Guéris : %d\n" % [
			sains, infectes, gueris
		]
		+ "Rumeur du puits : %d" % rumeurs
	)

	label_reseau.text = (
		"Pont Python : connecté"
		if flux.connecte
		else "En attente du village"
	)

	label_annonce.text = annonce if annonce != "" else ""

	actualiser_conversations()
	actualiser_details()


# ============================================================
# COMMANDES ET BOUCLE DE SIMULATION
# ============================================================

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_SPACE:
			basculer_pause()
			get_viewport().set_input_as_handled()

		elif event.keycode == KEY_R:
			redemarrer()
			get_viewport().set_input_as_handled()

	elif (
		event is InputEventMouseButton
		and event.pressed
		and event.button_index == MOUSE_BUTTON_LEFT
	):
		selectionner_habitant(event.position)


func selectionner_habitant(position_souris: Vector2) -> void:
	var meilleur_id := ""
	var meilleure_distance := 35.0

	for id in visuels:
		var h: VisuelHabitant = visuels[id]

		if not is_instance_valid(h.personnage):
			continue

		var position_ecran := camera.unproject_position(
			h.personnage.global_position + Vector3(0, 1.0, 0)
		)

		var distance := position_ecran.distance_to(position_souris)

		if distance < meilleure_distance:
			meilleure_distance = distance
			meilleur_id = id

	selection = meilleur_id
	actualiser_details()


func connecter_flux() -> void:
	flux.connecter()


func recevoir_flux(delta: float) -> void:
	flux.lire(delta)


func _process(delta: float) -> void:
	recevoir_flux(delta)
	var suivant := lecture.prochain_tour(delta, validation)
	if suivant >= 0:
		appliquer_tour(suivant)

	if not en_pause or validation:
		for visuel in visuels.values():
			visuel.pos = visuel.pos.move_toward(visuel.cible, 3.0 * delta)
			visuel.personnage.position = visuel.pos

	actualiser_interface()
	if not lecture.fin_presentee and lecture.fin_disponible():
		lecture.fin_presentee = true
		evenement_applique.emit(fin_run)
	verifier_fin_validation()
