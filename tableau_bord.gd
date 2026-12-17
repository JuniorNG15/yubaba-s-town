extends CanvasLayer

const API := "http://127.0.0.1:8780/api/"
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
var mode := OptionButton.new()
var strategie := OptionButton.new()
var habitant := OptionButton.new()
var decision_habitant := OptionButton.new()
var defilement_affectations := ScrollContainer.new()
var recapitulatif := Label.new()
var affectations: Dictionary = {}
var rag := CheckButton.new()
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
		var actifs := "En cours" if not points.is_empty() and points.back().has("sante_detaillee") else "Infectés"
		legende(police, ["Sains", actifs, "Guéris"], couleurs, 0, 23)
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

var scenario_social := OptionButton.new()
var historique_social := OptionButton.new()
var details_sociaux := Label.new()
var discussions_sociales: Dictionary = {}
var pause_tour := SpinBox.new()
var graine_aleatoire := CheckBox.new()
var suivre_discussions := CheckBox.new()
var compteur_discussions := Label.new()
var ouvrir_reprise := Button.new()
var discussion_precedente := ""
var choix_rumeur := OptionButton.new()
var resume_rumeur := Label.new()
var relais_rumeur := ItemList.new()
var rumeurs_suivies: Dictionary = {}
var indication_mode_social := Label.new()
var rag_laya := OptionButton.new()
var objectif_tomas := CheckBox.new()
var dialogues_ollama := CheckBox.new()
var bilan_laya := Label.new()
var routages_laya := 0
var decisions_laya_llm := 0
var replis_routeur := 0
const OPTION_SANTE_ETENDUE := 4
const OPTION_SANTE_SOCIALE := 5
const OPTION_LAYA := 6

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
	construire_demarrage()
	var jouer := Button.new()
	jouer.text = "Jouer · santé étendue et discussions"
	jouer.name = "Jouer"
	colonne_demarrage.add_child(jouer)
	colonne_demarrage.move_child(jouer, 0)
	jouer.pressed.connect(func():
		if not commandes_autorisees or actif or not action.is_empty():
			return
		scenario_social.select(OPTION_SANTE_SOCIALE)
		actualiser_controles_mode()
		envoyer("start", configuration()))
	var experimenter := Button.new()
	experimenter.text = "Expérimenter · choisir les réglages"
	experimenter.name = "Experimenter"
	colonne_demarrage.add_child(experimenter)
	colonne_demarrage.move_child(experimenter, 1)
	experimenter.pressed.connect(func(): onglets.current_tab = 1)
	scenario_social.add_item("Historique")
	scenario_social.add_item("V2 · intervention manuelle")
	scenario_social.add_item("V2 · démonstration avec objection")
	scenario_social.add_item("V2 · démonstration sans objection")
	scenario_social.add_item("Santé étendue · expérimental")
	scenario_social.add_item("Santé étendue · discussions V2")
	scenario_social.add_item("Routeur Laya · expérimental")
	var titre_social := Label.new()
	titre_social.text = "Mode de simulation"
	colonne.add_child(titre_social)
	scenario_social.fit_to_longest_item = false
	scenario_social.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	colonne.add_child(scenario_social)
	indication_mode_social.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	colonne.add_child(indication_mode_social)
	rag_laya.add_item("Aucun")
	rag_laya.add_item("BM25")
	rag_laya.add_item("Vectoriel")
	rag_laya.select(1)
	champ("Documents Laya", rag_laya)
	objectif_tomas.text = "Tomas tient son étal"
	objectif_tomas.button_pressed = true
	colonne.add_child(objectif_tomas)
	dialogues_ollama.text = "Formulation Ollama (essai limité)"
	dialogues_ollama.tooltip_text = "Deux questions au maximum, lors des premiers relais de rumeurs."
	colonne.add_child(dialogues_ollama)
	var social := VBoxContainer.new()
	ajouter_onglet("Discussions", social)
	compteur_discussions.text = "0 discussion"
	compteur_discussions.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	social.add_child(compteur_discussions)
	historique_social.fit_to_longest_item = false
	historique_social.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	social.add_child(historique_social)
	suivre_discussions.text = "Suivre les nouveaux échanges"
	suivre_discussions.button_pressed = true
	social.add_child(suivre_discussions)
	var derniere_discussion := Button.new()
	derniere_discussion.text = "Dernière discussion"
	derniere_discussion.pressed.connect(func():
		var index := historique_social.item_count - 1
		if index >= 0:
			historique_social.select(index)
			afficher_discussion(index))
	social.add_child(derniere_discussion)
	ouvrir_reprise.text = "Voir l’échange précédent"
	ouvrir_reprise.hide()
	ouvrir_reprise.pressed.connect(func():
		ouvrir_discussion(discussion_precedente))
	social.add_child(ouvrir_reprise)
	var rumeurs := VBoxContainer.new()
	ajouter_onglet("Rumeurs", rumeurs)
	choix_rumeur.fit_to_longest_item = false
	choix_rumeur.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	rumeurs.add_child(choix_rumeur)
	resume_rumeur.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	resume_rumeur.text = "Injecte une rumeur dans Intervenir pour suivre sa propagation."
	rumeurs.add_child(resume_rumeur)
	relais_rumeur.custom_minimum_size.y = 150
	rumeurs.add_child(relais_rumeur)
	choix_rumeur.item_selected.connect(func(_index: int): afficher_rumeur())
	relais_rumeur.item_selected.connect(func(index: int):
		ouvrir_discussion(str(relais_rumeur.get_item_metadata(index))))
	onglets.tab_changed.connect(func(index: int):
		if onglets.get_tab_title(index) == "Rumeurs":
			afficher_rumeur())
	social.add_child(details_sociaux)
	details_sociaux.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	details_sociaux.text = "Les premiers échanges apparaîtront lorsque des habitants se rencontreront."
	historique_social.item_selected.connect(func(index: int):
		suivre_discussions.button_pressed = false
		afficher_discussion(index))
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
	champ("Graine", graine)
	graine.max_value = 2147483647
	graine.value = 42
	graine_aleatoire.text = "Nouvelle graine à chaque partie V2 manuelle"
	graine_aleatoire.button_pressed = true
	colonne.add_child(graine_aleatoire)
	champ("Pause entre les tours (s)", pause_tour)
	pause_tour.min_value = 0.5
	pause_tour.max_value = 10.0
	pause_tour.step = 0.5
	pause_tour.value = 2.0
	champ("Tours", tours)
	tours.min_value = 1
	tours.max_value = 10000
	tours.value = 30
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
	courbes.custom_minimum_size.y = 186
	courbes.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bilan.add_child(courbes)
	bilan_laya.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bilan_laya.hide()
	bilan.add_child(bilan_laya)
	for label in [delais, metriques, incidents]:
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		bilan.add_child(label)
	cout.text = "Coût API local : 0 EUR · énergie non mesurée"
	cout.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bilan.add_child(cout)
	incidents.add_theme_color_override("font_color", Color("ff9999"))
	scenario_social.item_selected.connect(func(_index: int): actualiser_controles_mode())
	actualiser_controles_mode()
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
	titre_village.text = "Village · 7 profils de base"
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
	politique_ctrl.fit_to_longest_item = false
	politique_ctrl.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	champ("Politique", politique_ctrl, colonne_demarrage)
	var titre_metriques := Label.new()
	titre_metriques.text = "Métriques backend"
	titre_metriques.add_theme_color_override("font_color", ACCENT)
	colonne_demarrage.add_child(titre_metriques)
	metriques_demarrage.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	metriques_demarrage.text = "En attente des données du backend…"
	colonne_demarrage.add_child(metriques_demarrage)

func actualiser_controles_mode() -> void:
	var etendu := scenario_social.selected in [OPTION_SANTE_ETENDUE, OPTION_SANTE_SOCIALE]
	var mode_v2 := scenario_social.selected in [1, 2, 3, OPTION_SANTE_SOCIALE]
	var laya := scenario_social.selected == OPTION_LAYA
	var demonstration := scenario_social.selected in [2, 3]
	indication_mode_social.text = (
		"Règles synchrones · 7 habitants · 40 tours · graine 3698 · paramètres sanitaires de référence."
		if demonstration else "Règles synchrones · états sanitaires étendus." if etendu else "Règles synchrones.")
	if laya:
		indication_mode_social.text = "Routage S1/S2 pour Ilse. Les autres habitants utilisent les règles."
	elif scenario_social.selected == OPTION_SANTE_SOCIALE:
		indication_mode_social.text = "Règles par défaut. Choisis un modèle pour les habitants de ton choix."
	indication_mode_social.visible = mode_v2 or etendu or laya
	mode.disabled = mode_v2 or etendu or laya
	strategie.disabled = mode_v2 or etendu or laya
	decision_habitant.disabled = mode_v2 or etendu or laya
	if scenario_social.selected == OPTION_SANTE_SOCIALE:
		decision_habitant.disabled = false
	rag.disabled = mode_v2 or etendu or laya
	rag_laya.get_parent().visible = laya
	objectif_tomas.visible = etendu
	dialogues_ollama.visible = mode_v2 and not demonstration
	graine_aleatoire.visible = mode_v2 and not demonstration
	pause_tour.editable = true
	var description := "Le mode choisi fixe ces paramètres pour conserver une expérience comparable."
	for controle in [mode, strategie, decision_habitant, rag]:
		controle.tooltip_text = description if controle.disabled else ""
	for controle in [agents, graine, tours, beta_ctrl, gamma_ctrl, delai_ctrl]:
		controle.editable = not demonstration
	politique_ctrl.disabled = demonstration

func disposer() -> void:
	var taille := get_viewport().get_visible_rect().size
	var largeur := minf(clampf(taille.x * 0.32, 270, 360), taille.x - 24)
	var largeur_gauche := minf(clampf(taille.x * 0.285, 245, 360), maxf(0, taille.x - largeur - 36))
	panneau.position = Vector2(taille.x - largeur - 12, 12)
	panneau.size = Vector2(largeur, taille.y - 24)
	var fiche_position := Vector2(12, 216)
	var fiche_taille := Vector2(largeur_gauche, maxf(0, taille.y - fiche_position.y - 12))
	village.label_details.custom_minimum_size = Vector2.ZERO
	for fiche in [village.panneau_details, village.panneau_conversations]:
		fiche.position = fiche_position
		fiche.size = fiche_taille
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
	var config := {"nombre_agents": int(agents.value), "mode": "synchrone" if mode.selected == 0 else "asynchrone", "strategie": "regles" if strategie.selected == 0 else "hybride", "rag": rag.button_pressed, "graine": int(graine.value), "tours": int(tours.value)}
	config.merge({"beta": beta_ctrl.value, "gamma": gamma_ctrl.value,
		"delai_bulletin": int(delai_ctrl.value),
		"politique": str(politique_ctrl.get_item_metadata(politique_ctrl.selected)),
		"pause": pause_tour.value})
	if scenario_social.selected == OPTION_LAYA:
		config.merge({"routeur_laya": true, "rag_routage": ["aucun", "bm25", "vectoriel"][rag_laya.selected],
			"agents_llm": ["Ilse"], "mode": "synchrone", "strategie": "regles", "rag": false,
			"pause": pause_tour.value, "llm_timeout": 45.0}, true)
		return config
	if scenario_social.selected in [OPTION_SANTE_ETENDUE, OPTION_SANTE_SOCIALE]:
		config.merge({"mode_sanitaire": "etendu", "mode": "synchrone",
			"strategie": "regles", "rag": false, "pause": pause_tour.value,
			"objectif_tomas": objectif_tomas.button_pressed}, true)
		if scenario_social.selected == OPTION_SANTE_ETENDUE:
			return config
	if scenario_social.selected > 0:
		config.merge({"mode_social": "social_v2", "mode": "synchrone",
			"strategie": "regles", "rag": false, "pause": pause_tour.value}, true)
		if scenario_social.selected in [2, 3]:
			config["nombre_agents"] = 7
			config["demonstration_sociale"] = "objection" if scenario_social.selected == 2 else "sans_objection"
			config["graine"] = 3698
			config["tours"] = 40
			config.merge({"beta": 0.25, "gamma": 0.1, "delai_bulletin": 2, "politique": "marche2"}, true)
		elif graine_aleatoire.button_pressed:
			graine.value = randi_range(1, 2147483647)
			config["graine"] = int(graine.value)
		if scenario_social.selected in [1, OPTION_SANTE_SOCIALE] and dialogues_ollama.button_pressed:
			config["dialogues_ollama"] = true
		if scenario_social.selected != OPTION_SANTE_SOCIALE:
			return config
	if not affectations.is_empty():
		var carte := {}
		for numero in affectations:
			carte["corvale-%03d" % numero] = affectations[numero]
		config["affectations"] = carte
		if scenario_social.selected == OPTION_SANTE_SOCIALE and carte.values().any(
				func(choix: String) -> bool: return choix != "regles"):
			config["llm_timeout"] = 45.0
	return config

func envoyer(route: String, charge: Dictionary) -> void:
	if not commandes_autorisees or not action.is_empty():
		return
	action = route
	erreur_action = false
	demarrer.disabled = true
	arreter.disabled = true
	var code := commande.request(API + route, ["Content-Type: application/json"], HTTPClient.METHOD_POST, JSON.stringify(charge))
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
	statut.text = {"start": "Simulation démarrée", "stop": "Arrêt demandé", "inject": "Message en attente du prochain tour"}.get(route, "Terminé")

func interroger() -> void:
	if commandes_autorisees and suivi.get_http_client_status() == HTTPClient.STATUS_DISCONNECTED:
		suivi.request(API + "state")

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
		"injection":
			enregistrer_rumeur(e)
		"routage_laya":
			routages_laya += 1
			if e.get("decision_llm", false):
				decisions_laya_llm += 1
			if e.get("source") == "heuristique":
				replis_routeur += 1
			bilan_laya.text = "Routages %d · Décisions Qwen %d · Replis du routeur %d\n%s · %s · %s · RAG %s" % [
				routages_laya, decisions_laya_llm, replis_routeur, e.get("habitant", ""),
				e.get("niveau", ""), e.get("modele", ""), e.get("moteur_rag", "aucun")]
			bilan_laya.text += "\nDernier choix · " + ("Qwen" if e.get("decision_llm", false)
				else "Règles après appel Qwen" if e.get("appel_effectue", false) else "Règles, circuit Qwen indisponible")
			bilan_laya.show()
		"conversation", "discussion_sociale":
			var historique := str(e["type"]) == "conversation"
			var identifiant := str(e.get("discussion_id",
				"conversation:%s" % e.get("event_id", historique_social.item_count)))
			if not discussions_sociales.has(identifiant):
				var noms: Array[String] = []
				if historique:
					noms.assign([str(e.get("avec", "")), str(e.get("habitant", ""))])
				else:
					for participant in e["participants"]:
						noms.append(str(participant["nom"]))
				var position := str(e.get("position_initiale", ""))
				var suffixe := " · " + position if not position.is_empty() else ""
				var noms_courts := ", ".join(noms)
				if noms_courts.length() > 23:
					noms_courts = noms_courts.left(22) + "…"
				historique_social.add_item("T%s · %s%s" % [e["tour"], noms_courts, suffixe])
				historique_social.set_item_metadata(historique_social.item_count - 1, identifiant)
			discussions_sociales[identifiant] = e.duplicate(true)
			if not historique:
				for preuve in e.get("preuves", []):
					var provenance := str(preuve.get("provenance", ""))
					if preuve.get("type") == "rumeur" and rumeurs_suivies.has(provenance):
						var echanges: Dictionary = rumeurs_suivies[provenance]["echanges"]
						echanges[identifiant] = str(preuve.get("source", ""))
			compteur_discussions.text = "%d discussions · dernier échange au tour %s" % [
				historique_social.item_count, e["tour"]]
			if historique_social.item_count == 1 or (not historique and e["participants"].size() == 3):
				var index := historique_social.item_count - 1
				historique_social.select(index)
				afficher_discussion(index)
		"tour_fin":
			if onglets.get_tab_title(onglets.current_tab) == "Rumeurs":
				afficher_rumeur()
			if scenario_social.selected not in [2, 3] and suivre_discussions.button_pressed:
				var index := historique_social.item_count - 1
				if index >= 0 and index != historique_social.selected:
					historique_social.select(index)
					afficher_discussion(index)
		"decision":
			var suite: Dictionary = e.get("suite_sociale", {})
			var identifiant := str(suite.get("discussion_id", ""))
			if discussions_sociales.has(identifiant):
				discussions_sociales[identifiant]["suite"] = suite
				afficher_discussion(historique_social.selected)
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
	var sante: Dictionary = donnees.get("sante_detaillee", {})
	if not sante.is_empty():
		lignes.append("Sains %d · Guéris %d" % [int(sante.get("S", 0)), int(sante.get("R", 0))])
		lignes.append("Exposés %d · Infectieux sans symptômes %d · Infectieux avec symptômes %d · Isolés %d" % [
			int(sante.get("E", 0)), int(sante.get("Ia", 0)), int(sante.get("Is", 0)), int(sante.get("D", 0))])
	for cle in ["accord", "exactitude", "contexte_commun", "rumeur", "confiance", "comportement", "contagion", "cumul"]:
		if donnees.has(cle):
			lignes.append("%s : %.2f" % [cle.capitalize().replace("_", " "), float(donnees[cle])])
	metriques.text = "\n".join(lignes) + "\nAppels IA : %d · %d tokens · %.0f ms" % [appels, tokens, millisecondes]
	var resume := ""
	if sante.is_empty() and (donnees.has("S") or donnees.has("I") or donnees.has("R")):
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

func enregistrer_rumeur(e: Dictionary) -> void:
	var id := str(e.get("id", ""))
	if id.is_empty() or rumeurs_suivies.has(id) or e.get("cible") != "puits" or e.get("source") != "Utilisateur":
		return
	rumeurs_suivies[id] = {"injection": e, "echanges": {}}
	var extrait := str(e.get("contenu", ""))
	if extrait.length() > 24:
		extrait = extrait.left(23) + "…"
	choix_rumeur.add_item("T%s · %s" % [e["tour"], extrait])
	choix_rumeur.set_item_metadata(choix_rumeur.item_count - 1, id)
	if choix_rumeur.item_count == 1:
		choix_rumeur.select(0)
		afficher_rumeur()

func nom_source_rumeur(id: String) -> String:
	var habitant = village.habitants.get(id)
	return habitant.nom if habitant != null else id

func afficher_rumeur() -> void:
	if choix_rumeur.selected < 0:
		return
	var id := str(choix_rumeur.get_item_metadata(choix_rumeur.selected))
	var suivi: Dictionary = rumeurs_suivies[id]
	var injection: Dictionary = suivi["injection"]
	var destinataire := str(injection.get("destinataire_id", ""))
	var premier := nom_source_rumeur(destinataire) if not destinataire.is_empty() else "Diffusion à tous les habitants"
	var lignes: Array[String] = ["%s\nOrigine · %s · tour %s\nPremier envoi · %s" % [
		injection["contenu"], injection["source"], injection["tour"], premier]]
	var echanges: Dictionary = suivi["echanges"]
	relais_rumeur.clear()
	for identifiant in echanges:
		var d: Dictionary = discussions_sociales[identifiant]
		var source := nom_source_rumeur(echanges[identifiant])
		var auditeur := str(d.get("habitant", ""))
		var titre := "%s → %s" % [source, auditeur] if source != auditeur else auditeur + " · évaluation"
		relais_rumeur.add_item("T%s · %s" % [d["tour"], titre])
		relais_rumeur.set_item_metadata(relais_rumeur.item_count - 1, identifiant)
		var variation := 100.0 * (float(d["apres"]) - float(d["avant"]))
		lignes.append("T%s · %s · %+.2f points sur le puits" % [d["tour"], titre, variation])
		var suite: Dictionary = d.get("suite", {})
		var contributions: Dictionary = d.get("facteurs", {}).get("contributions", {})
		if suite.get("causal", false) and not is_zero_approx(float(contributions.get(id, 0.0))):
			lignes.append("Décision liée à l’échange · %s · %s" % [suite["choix"], suite["motif"]])
	if echanges.is_empty():
		lignes.append("Aucun relais enregistré pour cette rumeur.")
	else:
		lignes.append("Sélectionne un échange dans la liste pour ouvrir sa discussion.")
	resume_rumeur.text = "\n\n".join(lignes)

func ouvrir_discussion(identifiant: String) -> void:
	for index in range(historique_social.item_count):
		if historique_social.get_item_metadata(index) == identifiant:
			suivre_discussions.button_pressed = false
			onglets.current_tab = historique_social.get_parent().get_parent().get_index()
			historique_social.select(index)
			afficher_discussion(index)
			return

func afficher_discussion(index: int) -> void:
	if index < 0:
		return
	var d: Dictionary = discussions_sociales[historique_social.get_item_metadata(index)]
	var reprise: Dictionary = d.get("reprise", {})
	discussion_precedente = str(reprise.get("discussion_id", ""))
	ouvrir_reprise.visible = discussions_sociales.has(discussion_precedente)
	if d.get("type") == "conversation":
		var sujet_historique := "Hypothèse du puits" if d.get("message") == "puits" else "Transmission par contact"
		details_sociaux.text = "Tour %s · %s · %s\n\n%s\n%s\n\n%s\n%s\n\nMessage %s" % [
			d.get("tour", "?"), d.get("lieu", ""), sujet_historique,
			d.get("avec", ""), d.get("texte", ""), d.get("habitant", ""), d.get("reponse", ""),
			"accepté" if d.get("accepte", false) else "refusé"]
		return
	var sujet := "Hypothèse du puits" if d.get("sujet", "puits") == "puits" else "Transmission par contact"
	var lignes: Array[String] = ["Tour %s · %s · %s" % [d["tour"], d["lieu"], sujet], "",
		"Avant la discussion"]
	if not reprise.is_empty():
		lignes.insert(2, "Reprend un échange du tour %s avec %s." % [reprise["tour"], reprise["interlocuteur"]])
	for p in d["participants"]:
		var infos: Array = p["informations"]
		lignes.append("%s · puits %.1f %% · contacts %.1f %%\n%s" % [p["nom"],
			100 * float(p["puits"]), 100 * float(p["contact"]), ", ".join(infos) if not infos.is_empty() else "Aucune preuve citée déjà connue"])
	lignes.append("")
	for acte in d["actes"]:
		lignes.append("%s · %s\n%s" % [acte["auteur"], acte["type"], acte["texte"]])
	var formulation: Dictionary = d.get("formulation", {})
	if not formulation.is_empty():
		var resultat := "Variante choisie par Ollama" if formulation["statut"] == "ollama" else "Formulation standard après repli Ollama"
		lignes.append("%s · %s · %.2f s" % [
			resultat, formulation["modele"], float(formulation["ms"]) / 1000.0])
	lignes.append("\nProvenance des preuves")
	for preuve in d["preuves"]:
		lignes.append("%s · tour %s · %s\n%s" % [preuve["type"], preuve["tour"], preuve["id"], preuve["texte"]])
	var avant := float(d["avant"])
	var apres := float(d["apres"])
	lignes.append("\n%s · %.2f %% → %.2f %% (%+.2f points)" % [
		d.get("habitant", "Tomas"), 100 * avant, 100 * apres, 100 * (apres - avant)])
	var facteurs: Dictionary = d["facteurs"]
	for provenance in facteurs["contributions"]:
		lignes.append("%s · poids signé %+.4f" % [provenance, facteurs["contributions"][provenance]])
	lignes.append("Confiance %.2f · objection %.2f · résistance %.2f · gain %.2f" % [
		facteurs["confiance"], facteurs["objection"], facteurs["resistance"], facteurs["gain"]])
	lignes.append(str(d["incertitude"]))
	var suite: Dictionary = d.get("suite", {})
	if not suite.is_empty():
		lignes.append("\nDécision suivante · %s\n%s\n%s" % [
			suite["choix"], suite["justification"], suite["motif"]])
		if int(suite.get("autres_informations", 0)) > 0:
			lignes.append("Les autres informations du tour sont prises en compte dans les deux scénarios.")
		if suite.has("choix_sans"):
			lignes.append("Sans l’effet de la discussion · %s (%s)" % [suite["choix_sans"], suite["regle_sans"]])
		if suite.has("destinations"):
			lignes.append("Destinations avec discussion · %s\nDestinations sans discussion · %s" % [
				", ".join(suite["destinations"]), ", ".join(suite["destinations_sans"])])
			if suite["causal"] and not suite["destination_modifiee"]:
				lignes.append("Options modifiées, destination inchangée.")
	details_sociaux.text = "\n".join(lignes)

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

func effacer() -> void:
	rumeurs_suivies.clear()
	choix_rumeur.clear()
	relais_rumeur.clear()
	resume_rumeur.text = "Injecte une rumeur dans Intervenir pour suivre sa propagation."
	ouvrir_reprise.hide()
	discussion_precedente = ""
	routages_laya = 0
	decisions_laya_llm = 0
	replis_routeur = 0
	bilan_laya.hide()
	discussions_sociales.clear()
	historique_social.clear()
	compteur_discussions.text = "0 discussion"
	details_sociaux.text = "Les premiers échanges apparaîtront lorsque des habitants se rencontreront."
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
	if village.tours_appliques.is_empty():
		return
	horloge.text = "Tour affiché : %d" % village.tour
	if debut > 0:
		var fin := fin_chronometre if fin_chronometre > 0 else Time.get_ticks_msec()
		horloge.text += "\nTemps réel : %.1f s" % ((fin - debut) / 1000.0)
