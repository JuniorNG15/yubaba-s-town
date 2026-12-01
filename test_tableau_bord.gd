extends SceneTree

var echecs := 0
var village = preload("res://node_3d.gd").new()

func verifier(condition: bool, message: String) -> void:
	if not condition:
		echecs += 1
		push_error(message)

func _initialize() -> void:
	call_deferred("tester")

func tester() -> void:
	root.add_child(village)
	village.set_process(false)
	var tableau = village.tableau
	tableau.set_process(false)
	verifier(tableau.onglets.get_tab_count() == 4 and tableau.onglets.get_tab_title(0) == "Démarrage" and
		tableau.onglets.get_tab_title(1) == "Simulation" and tableau.onglets.get_tab_title(2) == "Intervenir" and
		tableau.onglets.get_tab_title(3) == "Bilan", "onglets du tableau de bord")
	verifier(tableau.village_info.text.contains("Mara") and tableau.village_info.text.contains("Oren") and
		tableau.village_info.text.contains("infecté au départ"), "village prédéfini affiché")
	var demarrage: Dictionary = tableau.configuration()
	verifier(demarrage.beta == 0.25 and demarrage.gamma == 0.1 and demarrage.delai_bulletin == 2 and
		demarrage.politique == "marche2", "paramètres maladie par défaut")
	tableau.onglets.current_tab = 2
	verifier(tableau.contenu.is_visible_in_tree() and tableau.demarrer.is_visible_in_tree(), "interventions et commandes accessibles")
	tableau.onglets.current_tab = 1
	verifier(tableau.configuration().nombre_agents >= 7, "minimum habitants")
	tableau.mode.selected = 1
	tableau.strategie.selected = 1
	tableau.rag.button_pressed = true
	var config: Dictionary = tableau.configuration()
	verifier(config.mode == "asynchrone" and config.strategie == "hybride" and config.rag, "configuration")
	verifier(not config.has("affectations"), "sans choix personnalisé, stratégie générale seule")
	tableau.action = "start"
	tableau.reponse(HTTPRequest.RESULT_SUCCESS, 503, PackedStringArray(), '{"error":"Kafka indisponible"}'.to_utf8_buffer())
	tableau.etat_recu(HTTPRequest.RESULT_SUCCESS, 200, PackedStringArray(), '{"active":false}'.to_utf8_buffer())
	verifier(tableau.statut.text.contains("Action impossible (503)"), "échec de démarrage conservé après actualisation")
	for index in range(3):
		tableau.habitant.select(index)
		tableau.habitant.item_selected.emit(index)
		tableau.decision_habitant.select(index + 1)
		tableau.decision_habitant.item_selected.emit(index + 1)
	var attendues := {"corvale-001": "regles", "corvale-002": "qwen2.5:0.5b-instruct", "corvale-003": "qwen2.5:7b-instruct"}
	verifier(tableau.configuration().affectations == attendues, "carte envoyée au démarrage")
	verifier(tableau.recapitulatif.text == "Mara · Règles\nTomas · Modèle 0,5B (tous)\nIlse · Modèle 7B (tous)", "récapitulatif par habitant")
	tableau.habitant.select(0)
	tableau.habitant.item_selected.emit(0)
	verifier(tableau.decision_habitant.selected == 1, "choix restauré à la sélection")
	tableau.decision_habitant.select(0)
	tableau.decision_habitant.item_selected.emit(0)
	verifier(not tableau.configuration().affectations.has("corvale-001"), "retour à la stratégie générale")
	tableau.agents.value = 200
	verifier(tableau.habitant.item_count == 200 and tableau.habitant.get_item_text(199) == "Habitant 200", "population jusqu'à la limite de l'API")
	tableau.habitant.select(199)
	tableau.habitant.item_selected.emit(199)
	tableau.decision_habitant.select(3)
	tableau.decision_habitant.item_selected.emit(3)
	verifier(tableau.configuration().affectations.get("corvale-200") == "qwen2.5:7b-instruct", "identifiant du dernier habitant")
	tableau.agents.value = 7
	verifier(tableau.habitant.item_count == 7 and tableau.decision_habitant.selected == 0, "sélecteurs actualisés après réduction")
	verifier(not tableau.configuration().affectations.has("corvale-200") and tableau.configuration().affectations.size() == 2, "hors population écarté")
	village.run_filtre = "ancien"
	village.run_actif = "ancien"
	village.ids_recus["ancien1"] = true
	tableau.action = "start"
	tableau.reponse(HTTPRequest.RESULT_SUCCESS, 200, PackedStringArray(), '{"run_id":"nouveau"}'.to_utf8_buffer())
	verifier(village.run_filtre == "nouveau" and village.run_actif == "", "filtre conservé, run actif remis à zéro")
	verifier(village.ids_recus.is_empty() and village.evenements_par_tour.is_empty(), "ancien run vidé")
	village.appliquer_evenements(0, [
		{"type":"init", "tour":0, "habitant":"Mara", "etat":"S"},
		{"type":"conversation", "tour":0, "habitant":"Mara", "avec":"Tomas", "message":"puits",
			"texte":"La fièvre pourrait venir du puits.", "reponse":"Je doute. Noa semblait malade à l’atelier."},
		{"type":"indicateurs", "tour":0, "S":7, "I":1, "R":0, "accord":0.75, "exactitude":0.5},
		{"type":"appel_llm", "tour":0, "resultat":{"tokens_entree":10, "tokens_sortie":3, "ms":25}},
		{"type":"erreur_technique", "tour":0, "detail":"incident attendu"}])
	verifier(tableau.courbes.points.size() == 1 and tableau.donnees.S == 7, "indicateurs globaux")
	verifier(tableau.tokens == 13 and tableau.millisecondes == 25 and tableau.appels == 1, "coût appels")
	verifier(tableau.erreurs.size() == 1 and village.applications == 5, "erreurs globales et comptage")
	village.selection = "Mara"
	village.actualiser_details()
	verifier(village.label_details.text.contains("Tomas : La fièvre pourrait venir du puits.") and
		village.label_details.text.contains("Mara : Je doute. Noa semblait malade à l’atelier."), "dialogue contextualisé visible")
	verifier(not village.label_conversations.visible, "résumé masqué pendant la consultation d'une fiche")
	village.selection = ""
	village.actualiser_details()
	verifier(village.label_conversations.visible, "résumé rétabli à la fermeture de la fiche")
	village.tours_appliques[0] = true
	tableau.actif = false
	village.tour = 3
	tableau._process(0)
	village.tour = 4
	tableau._process(0)
	verifier(tableau.horloge.text.get_slice("\n", 0) == "Tour affiché : 4", "tour visuel actualisé après arrêt du moteur")
	tableau.etat_recu(HTTPRequest.RESULT_SUCCESS, 200, PackedStringArray(), '{"run_id":"ancien","sim_time":999}'.to_utf8_buffer())
	verifier(tableau.temps_simule != "999", "état étranger ignoré")
	tableau.recevoir({"type":"indicateurs", "llm":{"appels":2, "tokens_entree":20, "tokens_sortie":6, "ms":[25, 35]}, "temporel":{"violations":0, "delais_depasses":3}})
	verifier(tableau.appels == 2 and tableau.tokens == 26 and tableau.millisecondes == 60, "bilan LLM cumulatif et liste ms")
	verifier(tableau.metriques.text.contains("Fuites futures : 0") and tableau.metriques.text.contains("Délais dépassés : 3"), "violations distinctes des délais")
	verifier(tableau.cout.text.contains("0 EUR") and tableau.cout.text.contains("énergie non mesurée"), "coût local explicite")
	tableau.recevoir({"type":"indicateurs", "llm":{"appels":2, "tokens_entree":20, "tokens_sortie":6, "ms":[25, 35]}})
	verifier(tableau.tokens == 26 and tableau.millisecondes == 60, "bilan sans double comptage")
	village.vider()
	verifier(village.run_filtre == "nouveau" and tableau.courbes.points.is_empty(), "reset préserve filtre et vide courbes")
	village.queue_free()
	await process_frame
	print("TEST_TABLEAU_BORD echecs=%d" % echecs)
	quit(0 if echecs == 0 else 1)
