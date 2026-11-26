
extends Node3D

# ============================================================
# YUBABA'S TOWN - Village 3D
# Compatible avec Godot 4.x
# Communication avec le backend Python par TCP / JSON
# ============================================================

const HOTE := "127.0.0.1"
const PORT := 8765
const SECONDES_PAR_TOUR := 1.5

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

class Habitant extends RefCounted:
	var nom: String = ""
	var role: String = ""
	var quartier: String = ""
	var lieu: String = "Maison"

	var pos: Vector3 = Vector3.ZERO
	var cible: Vector3 = Vector3.ZERO

	var etat: String = "S"
	var confiance: float = 0.5
	var croyance_puits: float = 0.0
	var croyance_contact: float = 0.0

	var regle: String = "(aucune décision encore)"
	var detail: String = ""
	var souvenirs: Array[String] = []

	var vitesse: float = 3.0
	var personnage: Node3D
	var couleur_originale: Color = Color.WHITE


# -------------------- Simulation -----------------------------

var habitants: Dictionary = {}
var evenements_par_tour: Dictionary = {}

var run_filtre := ""
var run_actif := ""
var ids_recus: Dictionary = {}
var sequences_recues: Dictionary = {}
var tours_termines: Dictionary = {}
var tours_appliques: Dictionary = {}
var protocole_versionne := false
var fin_run: Dictionary = {}
var validation := false
var debut_validation := 0
var applications := 0
var comptes_types: Dictionary = {}
var rag_par_habitant: Dictionary = {}
var tour_max: int = 0
var tour: int = 0
var minuteur: float = 0.0
var en_pause: bool = false
var selection: String = ""

# Éléments repris de l'ancienne simulation 2D.
var lieux_fermes: Dictionary = {}
var annonce: String = ""
var conv_tour: Array[Dictionary] = []

# -------------------- Réseau TCP -----------------------------

var tcp := StreamPeerTCP.new()
var tampon := PackedByteArray()
var connecte: bool = false
var prochain_essai: float = 0.0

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
var panneau_details: PanelContainer
var label_details: Label
var bouton_pause: Button

# -------------------- Caméra ---------------------------------

var camera: Camera3D


func _ready() -> void:
	randomize()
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
		add_child(tableau)

	se_connecter()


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

func se_connecter() -> void:
	tcp = StreamPeerTCP.new()
	tampon = PackedByteArray()
	connecte = false

	tcp.connect_to_host(HOTE, PORT)


func lire_reseau(delta: float) -> void:
	tcp.poll()

	var statut := tcp.get_status()

	if statut == StreamPeerTCP.STATUS_CONNECTED:
		if not connecte:
			connecte = true
			# Conserver les IDs lors du rejeu du topic apres reconnexion.
			pass

		var n := tcp.get_available_bytes()

		if n > 0:
			var resultat := tcp.get_data(n)

			if resultat[0] == OK:
				tampon.append_array(resultat[1])
				traiter_tampon()

	elif statut == StreamPeerTCP.STATUS_NONE \
	or statut == StreamPeerTCP.STATUS_ERROR:
		connecte = false
		prochain_essai -= delta

		if prochain_essai <= 0.0:
			prochain_essai = 2.0
			se_connecter()


func traiter_tampon() -> void:
	# Les événements sont délimités par un retour à la ligne.
	var index := tampon.rfind(10)

	if index < 0:
		return

	var complet := tampon.slice(0, index + 1)
	tampon = tampon.slice(index + 1)

	var texte := complet.get_string_from_utf8()

	for ligne in texte.split("\n", false):
		ajouter_evenement(ligne)


# Enveloppe v1 : payload autoritaire, sequence globale consecutive (0 ou 1 initial).
func ajouter_evenement(ligne: String) -> void:
	var parseur := JSON.new()
	if parseur.parse(ligne) != OK:
		return
	var brut = parseur.data
	if not brut is Dictionary:
		return
	var versionne: bool = brut.has("schema_version") or brut.has("payload")
	var run_id := str(brut.get("run_id", ""))
	if not run_filtre.is_empty() and run_id != run_filtre:
		return
	if not run_actif.is_empty() and run_id != run_actif:
		return
	var e: Dictionary = brut.duplicate(true)
	if versionne:
		if brut.get("schema_version", 0) != 1 or not brut.get("payload") is Dictionary:
			return
		if run_id.is_empty() or str(brut.get("event_id", "")).is_empty() or (not brut.get("sequence") is float and not brut.get("sequence") is int):
			return
		if float(brut["sequence"]) < 0 or float(brut["sequence"]) != floor(float(brut["sequence"])):
			return
		e.merge(brut["payload"], true)
		e["type"] = brut.get("event_type", brut.get("type", ""))
		for cle in ["event_id", "run_id", "sequence"]:
			e[cle] = brut.get(cle, -1 if cle == "sequence" else "")
		if not e.has("habitant"):
			e["habitant"] = brut.get("agent_id", "")
	var type_evt := str(e.get("type", ""))
	if type_evt.is_empty() or (not e.has("tour") and type_evt != "run_fin"):
		return
	var t := int(e.get("tour", tour_max))
	if t < 0:
		return
	var id := str(e.get("event_id", ""))
	if not id.is_empty() and ids_recus.has(id):
		return
	if tours_appliques.has(t) and type_evt != "run_fin":
		if versionne or protocole_versionne:
			push_warning("Evenement tardif apres tour_fin : " + id)
			return
		if not id.is_empty():
			ids_recus[id] = true
		appliquer_evenements(t, [e])
		return
	if not run_id.is_empty():
		run_actif = run_id
	if not id.is_empty():
		ids_recus[id] = true
	if versionne:
		protocole_versionne = true
		var seq := int(e.get("sequence", -1))
		if seq >= 0:
			sequences_recues[seq] = true
	if type_evt == "run_fin":
		fin_run = e
		return
	if versionne:
		e["_reception_usec"] = Time.get_ticks_usec()
		var produit := unix_utc(str(brut.get("processed_at", "")))
		var reception := Time.get_unix_time_from_system()
		if produit >= 0.0 and reception >= produit:
			delais_reception_ms += (reception - produit) * 1000.0
			receptions_mesurees += 1
	if not evenements_par_tour.has(t):
		evenements_par_tour[t] = []
	evenements_par_tour[t].append(e)
	if type_evt == "tour_fin":
		protocole_versionne = true
		tours_termines[t] = e
	tour_max = maxi(tour_max, t)


func sequence_complete(seq: int) -> bool:
	for i in range(1, seq + 1):
		if not sequences_recues.has(i):
			return false
	return true


func tour_disponible(t: int) -> bool:
	if not evenements_par_tour.has(t):
		return false
	if not protocole_versionne:
		return true
	return tours_termines.has(t) and sequence_complete(int(tours_termines[t].get("sequence", -1)))


func compter_sir() -> Dictionary:
	var comptes := {"S": 0, "I": 0, "R": 0}
	for h in habitants.values():
		comptes[h.etat] += 1
	return comptes


var delais_reception_ms := 0.0
var receptions_mesurees := 0
var delais_application_ms := 0.0
var applications_mesurees := 0
var fin_presentee := false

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
	if fin_run.is_empty() or not tours_appliques.has(0) or tour < tour_max:
		return
	var dernier := int(fin_run.get("tour", tour_max))
	if tour < dernier or not tours_appliques.has(dernier):
		return
	if not sequence_complete(int(fin_run.get("sequence", -1))):
		return
	var final_sir = fin_run.get("comptes", fin_run.get("SIR", fin_run.get("sir", {})))
	var sir_correct: bool = final_sir is Dictionary
	var obtenu := compter_sir()
	if sir_correct:
		for etat in ["S", "I", "R"]:
			if not final_sir.has(etat) or final_sir[etat] != obtenu[etat]:
				sir_correct = false
	if not sir_correct:
		push_error("VALIDATION: SIR final different ou absent: attendu=%s obtenu=%s" % [final_sir, compter_sir()])
		get_tree().quit(1)
		return
	preuve_application(fin_run, dernier)
	print("VALIDATION_OK " + JSON.stringify({"run_id": run_actif,
		"appliques": applications, "types": comptes_types, "SIR": compter_sir()}))
	validation = false
	get_tree().quit(0)


func vider() -> void:
	evenements_par_tour.clear()
	tour_max = 0
	ids_recus.clear()
	sequences_recues.clear()
	tours_termines.clear()
	fin_run.clear()
	run_actif = ""
	protocole_versionne = false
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


func creer_habitant(nom: String, evenement: Dictionary) -> void:
	var h := Habitant.new()

	h.nom = nom
	h.etat = str(evenement.get("etat", "S"))
	h.role = str(evenement.get("role", ""))
	h.quartier = str(evenement.get("quartier", ""))
	h.confiance = float(evenement.get("confiance", 0.5))
	h.croyance_puits = float(evenement.get("croyance_puits", 0.0))
	h.croyance_contact = float(evenement.get("croyance_contact", 0.0))
	h.lieu = str(evenement.get("lieu", "Maison"))

	if not COULEURS.has(h.etat):
		h.etat = "S"

	h.pos = point_dans(h.lieu)
	h.cible = h.pos

	# Personnage construit avec des formes simples.
	var personnage := Node3D.new()
	personnage.name = "Habitant_" + nom
	add_child(personnage)
	h.personnage = personnage

	# Corps
	var corps := MeshInstance3D.new()
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.28
	capsule.height = 1.25
	corps.mesh = capsule
	corps.position.y = 0.72

	var mat_corps := StandardMaterial3D.new()
	mat_corps.albedo_color = COULEURS[h.etat]
	mat_corps.roughness = 0.8
	corps.material_override = mat_corps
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
	nom_3d.text = nom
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

	habitants[nom] = h
	actualiser_position(h)


func actualiser_position(h: Habitant) -> void:
	if not is_instance_valid(h.personnage):
		return

	h.personnage.position = h.pos

	var anneau := h.personnage.get_node_or_null("AnneauRumeur")
	if anneau:
		anneau.visible = h.croyance_puits > 0.5

	var corps := h.personnage.get_node_or_null("MeshInstance3D")
	if corps and corps is MeshInstance3D:
		var mat := StandardMaterial3D.new()
		mat.albedo_color = COULEURS.get(h.etat, COULEURS["S"])
		corps.material_override = mat


func appliquer_tour(t: int) -> void:
	if tours_appliques.has(t) or not tour_disponible(t):
		return
	var evenements: Array = evenements_par_tour.get(t, []).duplicate()
	if protocole_versionne:
		evenements.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
			return int(a.get("sequence", -1)) < int(b.get("sequence", -1)))
	appliquer_evenements(t, evenements)
	tours_appliques[t] = true


func appliquer_evenements(t: int, evenements: Array) -> void:
	if t > 0:
		conv_tour.clear()

	for evenement in evenements:
		var type_evt := str(evenement.get("type", ""))
		if type_evt not in ["init", "deplacement", "contamination", "guerison", "decision", "souvenir", "croyance", "confiance", "mesure", "conversation", "rag", "tour_fin", "indicateurs", "appel_llm", "erreur_technique"]:
			continue
		var nom := str(evenement.get("habitant", ""))

		if type_evt not in ["init", "mesure", "conversation", "tour_fin", "indicateurs", "appel_llm", "erreur_technique"] and not habitants.has(nom):
			continue
		if habitants.has(nom) and (evenement.has("rag") or evenement.has("documents")):
			rag_par_habitant[nom] = evenement.get("rag", evenement.get("documents"))
		if is_instance_valid(tableau):
			tableau.recevoir(evenement)
		match type_evt:
			"init":
				# Évite de créer deux fois le même personnage.
				if not habitants.has(nom):
					creer_habitant(nom, evenement)

			"deplacement":
				if habitants.has(nom):
					var h: Habitant = habitants[nom]
					var destination := str(evenement.get("vers", "Maison"))

					if batiments.has(destination):
						h.lieu = destination
						h.cible = point_dans(destination)

			"contamination":
				if habitants.has(nom):
					habitants[nom].etat = "I"

			"guerison":
				if habitants.has(nom):
					habitants[nom].etat = "R"

			"decision":
				if habitants.has(nom):
					habitants[nom].regle = str(
						evenement.get("regle", "")
					)
					habitants[nom].detail = str(
						evenement.get("detail", "")
					)

			"souvenir":
				if habitants.has(nom):
					var h: Habitant = habitants[nom]
					h.souvenirs.append(
						"Tour %d : %s" % [
							t,
							str(evenement.get("detail", ""))
						]
					)

					if h.souvenirs.size() > 3:
						h.souvenirs.pop_front()

			"croyance":
				if habitants.has(nom):
					var h: Habitant = habitants[nom]
					var cible_croyance := str(
						evenement.get("cible", "")
					)
					var valeur := float(evenement.get("valeur", 0.0))

					if cible_croyance == "puits":
						h.croyance_puits = valeur
					else:
						h.croyance_contact = valeur
					actualiser_position(h)

			"confiance":
				if habitants.has(nom):
					habitants[nom].confiance = float(
						evenement.get("valeur", habitants[nom].confiance)
					)

			"mesure":
				var lieu_mesure := str(evenement.get("lieu", ""))
				var action_mesure := str(evenement.get("action", ""))
				if action_mesure == "fermeture":
					lieux_fermes[lieu_mesure] = true
				else:
					lieux_fermes.erase(lieu_mesure)

				annonce = "Conseil, tour %d : %s du lieu %s (%s)" % [
					t,
					action_mesure,
					lieu_mesure,
					str(evenement.get("motif", ""))
				]
				actualiser_fermeture(lieu_mesure)

			"rag":
				rag_par_habitant[nom] = evenement.get("rag", evenement.get("documents", evenement))
			"conversation":
				conv_tour.append({
					"a": str(evenement.get("avec", "")),
					"b": nom,
					"msg": str(evenement.get("message", "puits")),
					"ok": bool(evenement.get("accepte", false)),
					"texte": str(evenement.get("texte", "")),
					"reponse": str(evenement.get("reponse", ""))
				})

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
	for h in habitants.values():
		if is_instance_valid(h.personnage):
			h.personnage.queue_free()

	habitants.clear()
	tours_appliques.clear()
	rag_par_habitant.clear()
	applications = 0
	comptes_types.clear()
	lieux_fermes.clear()
	conv_tour.clear()
	fin_presentee = false
	annonce = ""
	selection = ""
	tour = 0
	minuteur = 0.0

	# Retire les marqueurs de fermeture et les textes de l'annonce.
	for nom_lieu in batiments.keys():
		actualiser_fermeture(str(nom_lieu))

	if is_instance_valid(tableau):
		tableau.effacer()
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

	panneau_conversations = PanelContainer.new()
	panneau_conversations.position = Vector2(12, 216)
	panneau_conversations.size = Vector2(334, 150)
	interface.add_child(panneau_conversations)
	var defilement_conversations := ScrollContainer.new()
	defilement_conversations.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	panneau_conversations.add_child(defilement_conversations)
	label_conversations = Label.new()
	label_conversations.add_theme_font_size_override("font_size", 14)
	label_conversations.add_theme_color_override("font_color", Color("#d8c9f3"))
	label_conversations.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label_conversations.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	defilement_conversations.add_child(label_conversations)

	bouton_pause = Button.new()
	bouton_pause.text = "Pause"
	bouton_pause.position = Vector2(24, 133)
	bouton_pause.pressed.connect(basculer_pause)
	interface.add_child(bouton_pause)

	panneau_details = PanelContainer.new()
	panneau_details.position = Vector2(18, 230)
	panneau_details.size = Vector2(380, 250)
	panneau_details.visible = false
	interface.add_child(panneau_details)

	label_details = Label.new()
	label_details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label_details.add_theme_font_size_override("font_size", 14)
	label_details.custom_minimum_size = Vector2(350, 220)
	var defilement := ScrollContainer.new()
	defilement.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	panneau_details.add_child(defilement)
	label_details.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	defilement.add_child(label_details)


func basculer_pause() -> void:
	en_pause = not en_pause
	bouton_pause.text = "Reprendre" if en_pause else "Pause"


func actualiser_details() -> void:
	if not is_instance_valid(panneau_details):
		return

	if selection == "" or not habitants.has(selection):
		panneau_details.visible = false
		label_conversations.show()
		panneau_conversations.visible = not label_conversations.text.is_empty()
		return

	var h: Habitant = habitants[selection]
	var dialogues := PackedStringArray()
	for conversation in conv_tour:
		if selection != conversation["a"] and selection != conversation["b"]:
			continue
		if not conversation["texte"].is_empty():
			dialogues.append("%s : %s" % [conversation["a"], conversation["texte"]])
		if not conversation["reponse"].is_empty():
			dialogues.append("%s : %s" % [conversation["b"], conversation["reponse"]])

	panneau_details.visible = true
	label_conversations.hide()
	panneau_conversations.hide()
	label_details.text = (
		"%s\n" % h.nom
		+ "Rôle : %s\n" % h.role
		+ "Quartier : %s\n" % h.quartier
		+ "État : %s\n" % ETATS.get(h.etat, "Inconnu")
		+ "Lieu : %s\n\n" % h.lieu
		+ "Confiance dispensaire : %.2f\n" % h.confiance
		+ "Croyance contact : %.2f\n" % h.croyance_contact
		+ "Croyance puits : %.2f\n\n" % h.croyance_puits
		+ "Décision : %s\n" % h.regle
		+ h.detail
	)
	if not dialogues.is_empty():
		label_details.text += "\n\nDialogues du tour\n" + "\n".join(dialogues)
	label_details.text += "\n\nSouvenirs :\n" + "\n".join(h.souvenirs)
	if rag_par_habitant.has(selection):
		label_details.text += "\nRAG : " + JSON.stringify(rag_par_habitant[selection])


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
		if connecte
		else "En attente du village"
	)

	label_annonce.text = annonce if annonce != "" else ""

	var lignes_conversations: Array[String] = []
	for conversation in conv_tour:
		var type_message := str(conversation.get("msg", "puits"))
		var couleur_message := "Puits" if type_message == "puits" else "Contacts"
		var statut_message := "accepté" if bool(conversation.get("ok", false)) else "refusé"
		lignes_conversations.append(
			"%s → %s : %s (%s)" % [
				str(conversation.get("a", "")),
				str(conversation.get("b", "")),
				couleur_message,
				statut_message
			]
		)
	label_conversations.text = (
		"Conversations du tour :\n" + "\n".join(lignes_conversations)
		if not lignes_conversations.is_empty()
		else ""
	)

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
	var meilleur_nom := ""
	var meilleure_distance := 35.0

	for nom in habitants:
		var h: Habitant = habitants[nom]

		if not is_instance_valid(h.personnage):
			continue

		var position_ecran := camera.unproject_position(
			h.personnage.global_position + Vector3(0, 1.0, 0)
		)

		var distance := position_ecran.distance_to(position_souris)

		if distance < meilleure_distance:
			meilleure_distance = distance
			meilleur_nom = nom

	selection = meilleur_nom
	actualiser_details()


func _process(delta: float) -> void:
	lire_reseau(delta)

	if not tours_appliques.has(0) and tour_disponible(0):
		appliquer_tour(0)

	if not en_pause or validation:
		minuteur += delta
		if (validation or minuteur >= SECONDES_PAR_TOUR) and tours_appliques.has(0):
			if tour_disponible(tour + 1):
				minuteur = 0.0
				tour += 1
				appliquer_tour(tour)

		# Déplacement progressif des habitants.
		for h in habitants.values():
			h.pos = h.pos.move_toward(
				h.cible,
				h.vitesse * delta
			)
			actualiser_position(h)

	actualiser_interface()
	if not fin_presentee and not fin_run.is_empty() and tours_appliques.has(int(fin_run.get("tour", -1))):
		fin_presentee = true
		if is_instance_valid(tableau):
			tableau.recevoir(fin_run)
	verifier_fin_validation()
