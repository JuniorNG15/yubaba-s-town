extends CanvasLayer

var api := "http://127.0.0.1:8780/api/"
const TEXTE := Color("edf4f1")
const TEXTE_SECONDAIRE := Color("acbdb9")
const ACCENT := Color("88d8b7")
# Même ordre que les profils du moteur, auquel correspondent les IDs historiques.
const NOMS_HABITANTS := ["Mara", "Tomas", "Ilse", "Bram", "Noa", "Oren", "Silan"]
const OPTIONS_DECISION := {
	"": "Par défaut",
	"regles": "Règles",
	"qwen2.5:1.5b-instruct": "Qwen 1,5B",
	"qwen2.5:3b-instruct": "Qwen 3B",
}
# Profils prédéfinis du backend (backend/monde.py + Oren/Silan dans monde_unifie.py).
const PROFILS_VILLAGE := [
	{"nom": "Mara", "role": "soignante", "quartier": "haut", "lieux": "Dispensaire, Marché", "confiance": 0.90},
	{"nom": "Tomas", "role": "commerçant", "quartier": "bas", "lieux": "Marché, Puits", "confiance": 0.50},
	{"nom": "Ilse", "role": "parent", "quartier": "bas", "lieux": "École, Marché, Puits", "confiance": 0.60},
	{"nom": "Bram", "role": "sceptique", "quartier": "bas", "lieux": "Atelier, Marché, Puits", "confiance": 0.20},
	{"nom": "Noa", "role": "personne âgée", "quartier": "haut", "lieux": "Marché, Dispensaire, Puits", "confiance": 0.80},
	{"nom": "Oren", "role": "ouvrier", "quartier": "bas", "lieux": "Atelier, Marché", "confiance": 0.45, "infecte": true},
	{"nom": "Silan", "role": "ouvrier", "quartier": "bas", "lieux": "Atelier, Marché", "confiance": 0.45, "infecte": true},
]
const POLITIQUES := {
	"aucune": "Aucune fermeture",
	"ecole2": "École fermée (2)",
	"marche1": "Marché fermé (1)",
	"marche2": "Marché fermé (2)",
	"marche3": "Marché fermé (3)",
	"ecole_marche2": "École + Marché (2)",
}
var village: Node3D
var commande := HTTPRequest.new()
var suivi := HTTPRequest.new()
var action := ""
var erreur_action := false
var commandes_autorisees := true
var panneau := PanelContainer.new()
var colonne := VBoxContainer.new()
var colonne_demarrage := VBoxContainer.new()
var village_info := Label.new()
var metriques_demarrage := Label.new()
var beta_ctrl := SpinBox.new()
var gamma_ctrl := SpinBox.new()
var delai_ctrl := SpinBox.new()
var politique_ctrl := OptionButton.new()
var onglets := TabContainer.new()
var statut := Label.new()
var metriques := Label.new()
var delais := Label.new()
var mesurer_delais_flux := true
var incidents := Label.new()
var horloge := Label.new()
var agents := SpinBox.new()
var graine := SpinBox.new()
var tours := SpinBox.new()
var pause_ctrl := SpinBox.new()
var mode := OptionButton.new()
var strategie := OptionButton.new()
var habitant := OptionButton.new()
var decision_habitant := OptionButton.new()
var defilement_affectations := ScrollContainer.new()
var recapitulatif := Label.new()
var affectations: Dictionary = {}
var rag := CheckButton.new()
var conversations := CheckButton.new()
var conversations_mode := OptionButton.new()
var liste_conversations_bord := ItemList.new()
var detail_conversations_bord := RichTextLabel.new()
var conversations_affichees := -1
var contenu := LineEdit.new()
var cible := OptionButton.new()
var valeur := HSlider.new()
var demarrer := Button.new()
var arreter := Button.new()
var debut := 0
var fin_chronometre := 0
var temps_simule := "—"
var actif := false
var donnees: Dictionary = {}
var appels := 0
var tokens := 0
var millisecondes := 0.0
var erreurs: Array[String] = []
var temporel: Dictionary = {}
var cout := Label.new()
var courbes := Courbes.new()

class Courbes extends Control:
	var points: Array[Dictionary] = []
	func _draw() -> void:
		draw_style_box(style(), Rect2(Vector2.ZERO, size))
		var couleurs := [Color("88d8b7"), Color("f1a393"), Color("8dbeff"), Color("f6d08b"), Color("c8acf2")]
		var cles := ["S", "I", "R", "accord", "exactitude"]
		var police := ThemeDB.fallback_font
		legende(police, ["Sains", "Infectés", "Guéris"], couleurs, 0, 23)
		legende(police, ["Accord", "Exactitude"], couleurs, 3, 112)
		for y in [34.0, 58.0, 82.0, 123.0, 147.0, 171.0]:
			draw_line(Vector2(14, y), Vector2(size.x - 14, y), Color("304149"), 1)
		for serie in range(5):
			var haut := 34.0 if serie < 3 else 123.0
			var maximum := 1.0
			if serie < 3:
				for p in points:
					maximum = maxf(maximum, float(p.get("S", 0)) + float(p.get("I", 0)) + float(p.get("R", 0)))
			var trace := PackedVector2Array()
			for i in range(points.size()):
				if not points[i].has(cles[serie]):
					continue
				trace.append(Vector2(14 + i * (size.x - 28) / maxi(1, points.size() - 1), haut + 48 * (1 - clampf(float(points[i][cles[serie]]) / maximum, 0, 1))))
			if trace.size() > 1:
				draw_polyline(trace, couleurs[serie], 2, true)
			elif trace.size() == 1:
				draw_circle(trace[0], 2, couleurs[serie])
	func legende(police: Font, libelles: Array, couleurs: Array, debut_couleur: int, y: float) -> void:
		var x := 15.0
		for i in range(libelles.size()):
			var couleur: Color = couleurs[debut_couleur + i]
			draw_circle(Vector2(x + 3, y - 4), 3, couleur, true)
			draw_string(police, Vector2(x + 12, y), libelles[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 13, couleur)
			x += police.get_string_size(libelles[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x + 24

	func style() -> StyleBoxFlat:
		var fond := StyleBoxFlat.new()
		fond.bg_color = Color("15232b")
		fond.border_color = Color("344752")
		fond.set_border_width_all(1)
		fond.set_corner_radius_all(12)
		return fond

func surface(fond: Color, bordure: Color, rayon: int = 9) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fond
	style.border_color = bordure
	style.set_border_width_all(1)
	style.set_corner_radius_all(rayon)
	style.content_margin_left = 10
	style.content_margin_right = 10
	style.content_margin_top = 5
	style.content_margin_bottom = 5
	return style

func appliquer_theme() -> void:
	var theme_local := Theme.new()
	theme_local.default_font_size = 14
	theme_local.set_color("font_color", "Label", TEXTE)
	for type in ["Button", "OptionButton", "LineEdit", "CheckButton"]:
		theme_local.set_color("font_color", type, TEXTE)
		theme_local.set_color("font_hover_color", type, TEXTE)
		theme_local.set_color("font_pressed_color", type, TEXTE)
		theme_local.set_color("font_focus_color", type, TEXTE)
		theme_local.set_stylebox("normal", type, surface(Color("23343d"), Color("3b5059")))
		theme_local.set_stylebox("hover", type, surface(Color("2b4347"), ACCENT))
		theme_local.set_stylebox("pressed", type, surface(Color("35504e"), ACCENT))
	theme_local.set_color("font_placeholder_color", "LineEdit", TEXTE_SECONDAIRE)
	theme_local.set_stylebox("panel", "PanelContainer", surface(Color("15232b"), Color("344752"), 12))
	var fond_onglets := StyleBoxEmpty.new()
	fond_onglets.content_margin_top = 9
	theme_local.set_stylebox("panel", "TabContainer", fond_onglets)
	theme_local.set_stylebox("tab_selected", "TabContainer", surface(Color("314943"), ACCENT))
	theme_local.set_stylebox("tab_unselected", "TabContainer", surface(Color("1a2931"), Color("344752")))
	theme_local.set_color("font_selected_color", "TabContainer", TEXTE)
	theme_local.set_color("font_unselected_color", "TabContainer", TEXTE_SECONDAIRE)
	theme_local.set_constant("h_separation", "TabContainer", 5)
	panneau.theme = theme_local
	village.panneau_details.theme = theme_local
	village.panneau_conversations.theme = theme_local
	var vert := Color("396457")
	demarrer.add_theme_stylebox_override("normal", surface(vert, ACCENT))
	demarrer.add_theme_stylebox_override("hover", surface(Color("477466"), ACCENT))

func ajouter_onglet(titre: String, contenu_onglet: VBoxContainer) -> void:
	var scroll := ScrollContainer.new()
	scroll.name = titre
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	onglets.add_child(scroll)
	scroll.add_child(contenu_onglet)
	contenu_onglet.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	contenu_onglet.add_theme_constant_override("separation", 7)

func _init() -> void:
	var hote := OS.get_environment("SERVEUR_HOTE").strip_edges()
	if hote.is_empty():
		hote = OS.get_environment("PONT_HOTE").strip_edges()
	if not hote.is_empty():
		api = "http://%s:8780/api/" % hote

func _ready() -> void:
	layer = 2
	add_child(commande)
	add_child(suivi)
	commande.timeout = 8
	suivi.timeout = 3
	commande.request_completed.connect(reponse)
	suivi.request_completed.connect(etat_recu)
	add_child(panneau)
	appliquer_theme()
	var disposition := VBoxContainer.new()
	disposition.add_theme_constant_override("separation", 10)
	panneau.add_child(disposition)
	var titre := Label.new()
	titre.text = "yubaba's-town"
	titre.add_theme_font_size_override("font_size", 26)
	disposition.add_child(titre)
	for label in [statut, horloge]:
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		label.add_theme_color_override("font_color", TEXTE_SECONDAIRE)
		disposition.add_child(label)
	disposition.add_child(onglets)
	onglets.size_flags_vertical = Control.SIZE_EXPAND_FILL
	ajouter_onglet("Démarrage", colonne_demarrage)
	ajouter_onglet("Simulation", colonne)
	var interventions := VBoxContainer.new()
	ajouter_onglet("Intervenir", interventions)
	var bilan := VBoxContainer.new()
	ajouter_onglet("Bilan", bilan)
	var conversations_onglet := VBoxContainer.new()
	ajouter_onglet("Conversations", conversations_onglet)
	construire_demarrage()
	var titre_conversations := Label.new()
	titre_conversations.text = "Échanges enregistrés — cliquez pour lire"
	titre_conversations.add_theme_color_override("font_color", ACCENT)
	conversations_onglet.add_child(titre_conversations)
	liste_conversations_bord.custom_minimum_size = Vector2(0, 170)
	liste_conversations_bord.size_flags_vertical = Control.SIZE_EXPAND_FILL
	liste_conversations_bord.item_selected.connect(afficher_conversation_bord)
	conversations_onglet.add_child(liste_conversations_bord)
	detail_conversations_bord.bbcode_enabled = false
	detail_conversations_bord.scroll_active = true
	detail_conversations_bord.custom_minimum_size = Vector2(0, 170)
	detail_conversations_bord.size_flags_vertical = Control.SIZE_EXPAND_FILL
	conversations_onglet.add_child(detail_conversations_bord)
	champ("Habitants", agents)
	agents.min_value = 7
	agents.max_value = 200
	agents.value = 12
	mode.add_item("Synchrone")
	mode.add_item("Asynchrone")
	champ("Rythme", mode)
	strategie.add_item("Règles")
	strategie.add_item("Hybride")
	champ("Stratégie générale", strategie)
	var titre_affectations := Label.new()
	titre_affectations.text = "Stratégie par habitant"
	titre_affectations.add_theme_color_override("font_color", ACCENT)
	colonne.add_child(titre_affectations)
	champ("Habitant", habitant)
	for choix in OPTIONS_DECISION:
		decision_habitant.add_item(OPTIONS_DECISION[choix])
		decision_habitant.set_item_metadata(decision_habitant.item_count - 1, choix)
	champ("Décision", decision_habitant)
	defilement_affectations.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	colonne.add_child(defilement_affectations)
	defilement_affectations.add_child(recapitulatif)
	recapitulatif.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	recapitulatif.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	habitant.item_selected.connect(func(_index: int): afficher_affectation())
	decision_habitant.item_selected.connect(changer_affectation)
	agents.value_changed.connect(actualiser_habitants)
	actualiser_habitants(agents.value)
	rag.text = "Documents RAG"
	colonne.add_child(rag)
	conversations.text = "Conversations"
	conversations.button_pressed = true
	colonne.add_child(conversations)
	conversations_mode.add_item("Dialogues locaux (instantanés)")
	conversations_mode.set_item_metadata(0, "local")
	conversations_mode.add_item("Dialogues LLM (Ollama)")
	conversations_mode.set_item_metadata(1, "llm")
	champ("Source des dialogues", conversations_mode)
	champ("Graine", graine)
	graine.max_value = 2147483647
	graine.value = 42
	champ("Tours", tours)
	tours.min_value = 1
	tours.max_value = 10000
	tours.value = 30
	pause_ctrl.min_value = 0
	pause_ctrl.max_value = 10
	pause_ctrl.step = 0.05
	pause_ctrl.value = 0.15
	champ("Pause par tour (s)", pause_ctrl)
	demarrer.text = "Démarrer"
	arreter.text = "Arrêter"
	var commandes_run := HBoxContainer.new()
	disposition.add_child(commandes_run)
	for bouton in [demarrer, arreter]:
		bouton.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		bouton.custom_minimum_size.y = 40
		commandes_run.add_child(bouton)
	demarrer.pressed.connect(func(): envoyer("start", configuration()))
	arreter.pressed.connect(func(): envoyer("stop", {}))
	contenu.placeholder_text = "Votre message au village"
	interventions.add_child(contenu)
	cible.add_item("Puits")
	cible.add_item("Contacts")
	champ("Sujet", cible, interventions)
	valeur.min_value = 0
	valeur.max_value = 1
	valeur.step = 0.05
	valeur.value = 1
	champ("Conviction (0 à 1)", valeur, interventions)
	var publier := Button.new()
	publier.text = "Diffuser le message"
	interventions.add_child(publier)
	publier.pressed.connect(func(): injecter("puits" if cible.selected == 0 else "contact", valeur.value))
	var boutons := HBoxContainer.new()
	interventions.add_child(boutons)
	for v in [1, 0]:
		var bouton := Button.new()
		bouton.text = "Rumeur puits" if v == 1 else "Démenti puits"
		bouton.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		boutons.add_child(bouton)
		bouton.pressed.connect(injecter.bind("puits", float(v)))
	for label in [delais, metriques, incidents]:
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		bilan.add_child(label)
	cout.text = "Coût API local : 0 EUR · énergie non mesurée"
	cout.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bilan.add_child(cout)
	incidents.add_theme_color_override("font_color", Color("ff9999"))
	add_child(courbes)
	courbes.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var minuterie := Timer.new()
	minuterie.wait_time = 2
	minuterie.timeout.connect(interroger)
	add_child(minuterie)
	minuterie.start()
	get_viewport().size_changed.connect(disposer)
	disposer()
	statut.text = "Prêt"

func champ(titre: String, controle: Control, parent: VBoxContainer = null) -> void:
	var ligne := HBoxContainer.new()
	var label := Label.new()
	label.text = titre
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	ligne.add_child(label)
	controle.custom_minimum_size.x = 120
	controle.custom_minimum_size.y = 30
	ligne.add_child(controle)
	(parent if parent != null else colonne).add_child(ligne)

func construire_demarrage() -> void:
	var titre_village := Label.new()
	titre_village.text = "Village prédéfini — 7 profils de base"
	titre_village.add_theme_color_override("font_color", ACCENT)
	colonne_demarrage.add_child(titre_village)
	village_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	village_info.add_theme_color_override("font_color", TEXTE_SECONDAIRE)
	var lignes := PackedStringArray()
	for profil in PROFILS_VILLAGE:
		var marque := " · infecté au départ" if profil.get("infecte", false) else ""
		lignes.append("%s — %s · quartier %s%s" % [profil["nom"], profil["role"], profil["quartier"], marque])
		lignes.append("    %s · confiance %.2f" % [profil["lieux"], profil["confiance"]])
	village_info.text = "\n".join(lignes)
	colonne_demarrage.add_child(village_info)
	var titre_maladie := Label.new()
	titre_maladie.text = "Paramètres de la maladie"
	titre_maladie.add_theme_color_override("font_color", ACCENT)
	colonne_demarrage.add_child(titre_maladie)
	beta_ctrl.min_value = 0.0
	beta_ctrl.max_value = 1.0
	beta_ctrl.step = 0.01
	beta_ctrl.value = 0.25
	champ("Beta (transmission)", beta_ctrl, colonne_demarrage)
	gamma_ctrl.min_value = 0.0
	gamma_ctrl.max_value = 1.0
	gamma_ctrl.step = 0.01
	gamma_ctrl.value = 0.1
	champ("Gamma (guérison)", gamma_ctrl, colonne_demarrage)
	delai_ctrl.min_value = 0
	delai_ctrl.max_value = 30
	delai_ctrl.value = 2
	champ("Délai bulletin", delai_ctrl, colonne_demarrage)
	for cle in POLITIQUES:
		politique_ctrl.add_item(POLITIQUES[cle])
		politique_ctrl.set_item_metadata(politique_ctrl.item_count - 1, cle)
	politique_ctrl.select(POLITIQUES.keys().find("marche2"))
	champ("Politique", politique_ctrl, colonne_demarrage)
	var titre_metriques := Label.new()
	titre_metriques.text = "Métriques backend"
	titre_metriques.add_theme_color_override("font_color", ACCENT)
	colonne_demarrage.add_child(titre_metriques)
	metriques_demarrage.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	metriques_demarrage.text = "En attente des données du backend…"
	colonne_demarrage.add_child(metriques_demarrage)

func disposer() -> void:
	var taille := get_viewport().get_visible_rect().size
	var largeur := clampf(taille.x * 0.29, 270, 345)
	var largeur_gauche := clampf(taille.x * 0.285, 245, 360)
	panneau.position = Vector2(taille.x - largeur - 12, 12)
	panneau.size = Vector2(largeur, taille.y - 24)
	courbes.position = Vector2(12, taille.y - 198)
	courbes.size = Vector2(largeur_gauche, 186)
	var fiche_position := Vector2(12, 216)
	var fiche_taille := Vector2(largeur_gauche, maxf(70, courbes.position.y - fiche_position.y - 12))
	village.label_details.custom_minimum_size = Vector2.ZERO
	village.panneau_conversations.position = fiche_position
	village.panneau_conversations.size = fiche_taille
	village.panneau_details.position = fiche_position
	village.panneau_details.size = fiche_taille
	village.bouton_conversations.position = Vector2(12, fiche_position.y - 34)
	village.panneau_etat.size.x = largeur_gauche
	village.label_annonce.size.x = largeur_gauche - 24
	village.label_statistiques.size.x = largeur_gauche - 24
	village.label_statistiques.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART

func nom_habitant(numero: int) -> String:
	return NOMS_HABITANTS[numero - 1] if numero <= NOMS_HABITANTS.size() else "Habitant %d" % numero

func actualiser_habitants(population: float) -> void:
	var selection := habitant.get_selected_id()
	habitant.clear()
	for numero in range(1, int(population) + 1):
		habitant.add_item(nom_habitant(numero), numero)
	habitant.select(clampi(selection, 1, int(population)) - 1)
	for numero in affectations.keys():
		if numero > int(population):
			affectations.erase(numero)
	afficher_affectation()
	actualiser_recapitulatif()

func afficher_affectation() -> void:
	var choix: String = affectations.get(habitant.get_selected_id(), "")
	decision_habitant.select(OPTIONS_DECISION.keys().find(choix))

func changer_affectation(index: int) -> void:
	var numero := habitant.get_selected_id()
	var choix: String = decision_habitant.get_item_metadata(index)
	if choix.is_empty():
		affectations.erase(numero)
	else:
		affectations[numero] = choix
	actualiser_recapitulatif()

func actualiser_recapitulatif() -> void:
	var lignes := PackedStringArray()
	for numero in range(1, habitant.item_count + 1):
		if affectations.has(numero):
			lignes.append("%s · %s" % [nom_habitant(numero), OPTIONS_DECISION[affectations[numero]]])
	recapitulatif.text = "\n".join(lignes)
	defilement_affectations.visible = not lignes.is_empty()
	defilement_affectations.custom_minimum_size.y = minf(4, lignes.size()) * recapitulatif.get_line_height() + 6

func configuration() -> Dictionary:
	var config := {"nombre_agents": int(agents.value), "mode": "synchrone" if mode.selected == 0 else "asynchrone", "strategie": "regles" if strategie.selected == 0 else "hybride", "rag": rag.button_pressed, "conversations": conversations.button_pressed, "conversations_mode": str(conversations_mode.get_item_metadata(conversations_mode.selected)), "graine": int(graine.value), "tours": int(tours.value), "pause": pause_ctrl.value, "beta": beta_ctrl.value, "gamma": gamma_ctrl.value, "delai_bulletin": int(delai_ctrl.value), "politique": str(politique_ctrl.get_item_metadata(politique_ctrl.selected))}
	if not affectations.is_empty():
		var carte := {}
		for numero in affectations:
			carte["corvale-%03d" % numero] = affectations[numero]
		config["affectations"] = carte
	return config

func envoyer(route: String, charge: Dictionary) -> void:
	if not commandes_autorisees or not action.is_empty():
		return
	action = route
	erreur_action = false
	demarrer.disabled = true
	arreter.disabled = true
	var code := commande.request(api + route, ["Content-Type: application/json"], HTTPClient.METHOD_POST, JSON.stringify(charge))
	if code != OK:
		terminer_commande()
		erreur_action = true
		statut.text = "Envoi impossible (%s)" % error_string(code)

func injecter(sujet: String, conviction: float) -> void:
	if contenu.text.strip_edges().is_empty():
		statut.text = "Saisissez un message avant de le diffuser."
		return
	envoyer("inject", {"source": "Utilisateur", "contenu": contenu.text.strip_edges(), "cible": sujet, "valeur": clampf(conviction, 0, 1)})

func terminer_commande() -> void:
	action = ""
	demarrer.disabled = false
	arreter.disabled = false

func reponse(resultat: int, code: int, _entetes: PackedStringArray, corps: PackedByteArray) -> void:
	var route := action
	terminer_commande()
	var rep = JSON.parse_string(corps.get_string_from_utf8())
	if resultat != HTTPRequest.RESULT_SUCCESS or code < 200 or code >= 300:
		erreur_action = true
		statut.text = "Action impossible (%d) : %s" % [code, str(rep) if rep != null else "service indisponible"]
		return
	if route == "start":
		if not rep is Dictionary or str(rep.get("run_id", "")).is_empty():
			erreur_action = true
			statut.text = "Démarrage non confirmé : réponse incomplète."
			return
		# Le filtre doit être posé avant toute reconnexion et survivre à vider().
		village.changer_run(str(rep["run_id"]))
		debut = Time.get_ticks_msec()
		actif = true
	elif route == "stop":
		actif = false
		fin_chronometre = Time.get_ticks_msec()
	elif route == "inject":
		if not rep is Dictionary or str(rep.get("injection_id", "")).is_empty():
			erreur_action = true
			statut.text = "Injection non confirmée : réponse incomplète."
			return
	statut.text = {"start": "Simulation démarrée", "stop": "Arrêt demandé", "inject": "Message en attente du prochain tour"}.get(route, "Terminé")

func interroger() -> void:
	if commandes_autorisees and suivi.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
		suivi.request(api + "state")

func etat_recu(resultat: int, code: int, _entetes: PackedStringArray, corps: PackedByteArray) -> void:
	if resultat != HTTPRequest.RESULT_SUCCESS or code != 200:
		if action.is_empty():
			statut.text = "Service indisponible · nouvelle tentative automatique"
		return
	var rep = JSON.parse_string(corps.get_string_from_utf8())
	if not rep is Dictionary:
		return
	if not village.run_filtre.is_empty() and str(rep.get("run_id", "")) != village.run_filtre:
		return
	if rep.has("sim_time"):
		temps_simule = str(rep["sim_time"])
	if rep.has("active"):
		actif = bool(rep["active"])
	var progression = rep.get("progress", {})
	if progression is Dictionary and progression.has("tour"):
		temps_simule = str(progression["tour"])
	if action.is_empty() and not erreur_action:
		statut.text = "Simulation en cours" if actif else "Simulation au repos"

func recevoir(e: Dictionary) -> void:
	if e.has("sim_time"):
		temps_simule = str(e["sim_time"])
	match str(e.get("type", "")):
		"run_fin":
			if fin_chronometre == 0:
				fin_chronometre = Time.get_ticks_msec()
			var bilan_temporel = e.get("temporel", {})
			if bilan_temporel is Dictionary and not bilan_temporel.is_empty():
				temporel = bilan_temporel.duplicate()
		"indicateurs":
			donnees = e.duplicate()
			# Les indicateurs sont un cumul autoritaire, pas de nouveaux appels.
			var bilan = e.get("llm", {})
			if bilan is Dictionary and not bilan.is_empty():
				appels = int(bilan.get("appels", appels))
				tokens = int(bilan.get("tokens_entree", 0)) + int(bilan.get("tokens_sortie", 0))
				var durees = bilan.get("ms", [])
				millisecondes = 0.0
				if durees is Array:
					for duree in durees:
						millisecondes += float(duree)
				elif durees is float or durees is int:
					millisecondes = float(durees)
			var mesures_temps = e.get("temporel", bilan.get("temporel", {}) if bilan is Dictionary else {})
			if mesures_temps is Dictionary:
				temporel = mesures_temps.duplicate()
			var point: Dictionary = village.compter_sir()
			point.merge(e, true)
			courbes.points.append(point)
			if courbes.points.size() > 300:
				courbes.points.pop_front()
			courbes.queue_redraw()
		"appel_llm":
			var r = e.get("resultat", e)
			if r is Dictionary:
				appels += 1
				tokens += int(r.get("tokens_entree", 0)) + int(r.get("tokens_sortie", 0))
				millisecondes += float(r.get("ms", 0))
		"erreur_technique":
			erreurs.append("Tour %s · %s : %s" % [e.get("tour", "?"), e.get("composant", ""), e.get("detail", e.get("categorie", "Erreur"))])
			if erreurs.size() > 5:
				erreurs.pop_front()
	var lignes: Array[String] = []
	for cle in ["accord", "exactitude", "contexte_commun", "rumeur", "confiance", "comportement", "contagion", "cumul"]:
		if donnees.has(cle):
			lignes.append("%s : %.2f" % [cle.capitalize().replace("_", " "), float(donnees[cle])])
	metriques.text = "\n".join(lignes) + "\nAppels IA : %d · %d tokens · %.0f ms" % [appels, tokens, millisecondes]
	var resume := ""
	if donnees.has("S") or donnees.has("I") or donnees.has("R"):
		resume = "Sains %d · Infectés %d · Guéris %d\n" % [int(donnees.get("S", 0)), int(donnees.get("I", 0)), int(donnees.get("R", 0))]
	metriques_demarrage.text = resume + "\n".join(lignes) + "\nAppels IA : %d · %d tokens · %.0f ms" % [appels, tokens, millisecondes]
	if not temporel.is_empty():
		metriques.text += "\nFuites futures : %d · Délais dépassés : %d" % [int(temporel.get("violations", 0)), int(temporel.get("delais_depasses", 0))]
		metriques.text += "\nDécisions : %d soumises · %d appliquées\n%d ignorées · %d saturées" % [int(temporel.get("soumis", 0)), int(temporel.get("appliques", 0)), int(temporel.get("ignores", 0)), int(temporel.get("satures", 0))]
		if temporel.has("abandonnees"):
			metriques.text += "\n%d abandons · %d réponses tardives · %d tokens · %.0f ms" % [
				int(temporel["abandonnees"]), int(temporel.get("reponses_tardives", 0)),
				int(temporel.get("tardives_tokens_entree", 0)) + int(temporel.get("tardives_tokens_sortie", 0)),
				float(temporel.get("tardives_ms", 0))]
			if str(e.get("type", "")) == "run_fin":
				metriques.text += "\nÀ l’arrêt : %d annulées · %d en cours · %d terminées" % [
					int(temporel.get("arret_annulees", 0)), int(temporel.get("arret_en_cours", 0)),
					int(temporel.get("arret_terminees", 0))]
	incidents.text = "\n".join(erreurs)

func actualiser_delais() -> void:
	if not mesurer_delais_flux:
		delais.text = "Délais réseau non mesurés en lecture locale"
		return
	var reception := "—"
	var application := "—"
	if village.receptions_mesurees > 0:
		reception = "%.0f ms" % (village.delais_reception_ms / village.receptions_mesurees)
	if village.applications_mesurees > 0:
		application = "%.0f ms" % (village.delais_application_ms / village.applications_mesurees)
	delais.text = "" if reception == "—" and application == "—" else (
		"Délais moyens · réception %s\nAttente avant application %s" % [reception, application])

func actualiser_conversations_bord() -> void:
	if not is_instance_valid(village):
		return
	var historique: Array = village.historique_conversations
	if historique.size() == conversations_affichees:
		return
	conversations_affichees = historique.size()
	liste_conversations_bord.clear()
	var debut := maxi(0, historique.size() - 300)
	for i in range(debut, historique.size()):
		var c: Dictionary = historique[i]
		var libelle := "T%s · %s ↔ %s" % [
			str(c.get("tour", 0)), str(c.get("a", "")), str(c.get("b", ""))]
		if not str(c.get("lieu", "")).is_empty():
			libelle += " · %s" % str(c.get("lieu", ""))
		liste_conversations_bord.add_item(libelle)
	if liste_conversations_bord.item_count > 0:
		var dernier := liste_conversations_bord.item_count - 1
		liste_conversations_bord.select(dernier)
		afficher_conversation_bord(dernier)


func afficher_conversation_bord(index: int) -> void:
	var historique: Array = village.historique_conversations
	var debut := maxi(0, historique.size() - 300)
	var vrai := debut + index
	if vrai < 0 or vrai >= historique.size():
		return
	var c: Dictionary = historique[vrai]
	detail_conversations_bord.text = "Tour %s · %s\n%s : %s\n\n%s : %s" % [
		str(c.get("tour", 0)), str(c.get("lieu", "")),
		str(c.get("a", "")), str(c.get("texte", "")),
		str(c.get("b", "")), str(c.get("reponse", ""))]


func effacer() -> void:
	donnees.clear()
	temporel.clear()
	courbes.points.clear()
	courbes.queue_redraw()
	erreurs.clear()
	appels = 0
	tokens = 0
	millisecondes = 0
	debut = 0
	fin_chronometre = 0
	actif = false
	temps_simule = "—"
	metriques.text = ""
	metriques_demarrage.text = "En attente des données du backend…"
	incidents.text = ""
	horloge.text = ""

func _process(_delta: float) -> void:
	actualiser_conversations_bord()
	if village.tours_appliques.is_empty():
		return
	horloge.text = "Tour affiché : %d" % village.tour
	if debut > 0:
		var fin := fin_chronometre if fin_chronometre > 0 else Time.get_ticks_msec()
		horloge.text += "\nTemps réel : %.1f s" % ((fin - debut) / 1000.0)
