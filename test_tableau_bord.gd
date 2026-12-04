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
	root.size = Vector2i(960, 600)
	root.add_child(village)
	village.set_process(false)
	var tableau = village.tableau
	tableau.set_process(false)
	verifier(tableau.onglets.get_tab_count() == 6 and tableau.onglets.get_tab_title(0) == "Démarrage" and
		tableau.onglets.get_tab_title(1) == "Simulation" and tableau.onglets.get_tab_title(2) == "Intervenir" and
		tableau.onglets.get_tab_title(3) == "Bilan" and tableau.onglets.get_tab_title(4) == "Discussions"
		and tableau.onglets.get_tab_title(5) == "Rumeurs",
		"onglets du tableau de bord")
	verifier(tableau.village_info.text.contains("Mara") and tableau.village_info.text.contains("Oren") and
		tableau.village_info.text.contains("infecté au départ"), "village prédéfini affiché")
	var demarrage: Dictionary = tableau.configuration()
	verifier(tableau.colonne_demarrage.has_node("Jouer") and tableau.pause_tour.editable
		and demarrage.pause == 2.0, "raccourci Jouer et pause réglable dans le mode Historique")
	tableau.colonne_demarrage.get_node("Experimenter").pressed.emit()
	verifier(tableau.onglets.current_tab == 1, "raccourci vers les réglages de simulation")
	verifier(demarrage.beta == 0.25 and demarrage.gamma == 0.1 and demarrage.delai_bulletin == 2 and
		demarrage.politique == "marche2", "paramètres maladie par défaut")
	tableau.scenario_social.select(2)
	tableau.actualiser_controles_mode()
	tableau.beta_ctrl.value = 0.6
	var social_config: Dictionary = tableau.configuration()
	verifier(social_config.mode_social == "social_v2" and social_config.nombre_agents == 7 and
		social_config.demonstration_sociale == "objection" and social_config.pause == 2.0 and
		social_config.beta == 0.25 and not tableau.beta_ctrl.editable and tableau.rag.disabled,
		"configuration de démonstration ralentie")
	tableau.scenario_social.select(1)
	tableau.actualiser_controles_mode()
	tableau.dialogues_ollama.button_pressed = true
	var partie_manuelle: Dictionary = tableau.configuration()
	verifier(tableau.dialogues_ollama.visible and partie_manuelle.dialogues_ollama,
		"formulation Ollama activable en V2 manuel")
	verifier(partie_manuelle.graine == int(tableau.graine.value) and not partie_manuelle.has("demonstration_sociale")
		and is_equal_approx(partie_manuelle.beta, 0.6) and tableau.beta_ctrl.editable,
		"partie spontanée et graine consultable")
	tableau.graine_aleatoire.button_pressed = false
	tableau.graine.value = 314
	tableau.pause_tour.value = 4.0
	partie_manuelle = tableau.configuration()
	verifier(partie_manuelle.graine == 314 and partie_manuelle.pause == 4.0,
		"graine fixée et pause personnalisée")
	tableau.scenario_social.select(0)
	tableau.actualiser_controles_mode()
	tableau.scenario_social.select(tableau.OPTION_SANTE_ETENDUE)
	tableau.actualiser_controles_mode()
	var sanitaire: Dictionary = tableau.configuration()
	verifier(sanitaire.mode_sanitaire == "etendu" and sanitaire.mode == "synchrone"
		and sanitaire.objectif_tomas and tableau.objectif_tomas.visible
		and not sanitaire.has("mode_social") and tableau.beta_ctrl.editable and tableau.rag.disabled,
		"mode sanitaire expérimental et paramètres modifiables")
	village.appliquer_evenements(0, [
		{"type": "init", "habitant": "Essai sanitaire", "etat": "S", "etat_sanitaire": "S"},
		{"type": "contamination", "habitant": "Essai sanitaire"},
		{"type": "etat_sanitaire", "habitant": "Essai sanitaire", "etat_avant": "S", "etat_sanitaire": "E"},
		{"type": "indicateurs", "sante_detaillee": {"S": 0, "E": 1, "Ia": 0, "Is": 0, "D": 0, "R": 0}}])
	village.appliquer_evenements(1, [{"type": "decision", "habitant": "Essai sanitaire",
		"regle": "R6_tenir_etal", "detail": "Va tenir son étal.",
		"objectif_role": {"nom": "Tenir son étal", "risque": 0.1, "seuil": 0.4, "marche_ouvert": true}}])
	village.selection = "Essai sanitaire"
	village.actualiser_details()
	verifier("Sain → Exposé" in village.label_details.text and "Exposés 1" in tableau.metriques.text,
		"transition détaillée affichée dans la fiche et le bilan")
	verifier("Objectif · Tenir son étal" in village.label_details.text and "Risque 10 %" in village.label_details.text,
		"raison de l’objectif visible dans la fiche")
	tableau.scenario_social.select(tableau.OPTION_SANTE_SOCIALE)
	tableau.actualiser_controles_mode()
	sanitaire = tableau.configuration()
	verifier(sanitaire.mode_sanitaire == "etendu" and sanitaire.mode_social == "social_v2" and
		not sanitaire.has("demonstration_sociale"), "santé étendue et rencontres spontanées")
	verifier(not tableau.decision_habitant.disabled and tableau.strategie.disabled and tableau.mode.disabled,
		"affectation individuelle disponible en mode sanitaire V2")
	tableau.affectations[3] = "qwen2.5:1.5b-instruct"
	sanitaire = tableau.configuration()
	verifier(sanitaire.affectations["corvale-003"] == "qwen2.5:1.5b-instruct"
		and sanitaire.llm_timeout == 45.0, "modèle individuel transmis au serveur")
	tableau.affectations.clear()
	tableau.scenario_social.select(tableau.OPTION_LAYA)
	tableau.actualiser_controles_mode()
	tableau.rag_laya.select(2)
	var laya: Dictionary = tableau.configuration()
	verifier(laya.routeur_laya and laya.rag_routage == "vectoriel" and laya.agents_llm == ["Ilse"] and
		not laya.has("mode_sanitaire") and not laya.has("mode_social"), "activation explicite du mode Laya")
	village.appliquer_evenements(0, [{"type": "routage_laya", "habitant": "Ilse", "niveau": "S2",
		"source": "laya", "modele": "qwen2.5:3b-instruct", "moteur_rag": "vectoriel", "decision_llm": true}])
	verifier("Décisions Qwen 1" in tableau.bilan_laya.text and "vectoriel" in tableau.bilan_laya.text, "bilan du routage")
	village.vider()
	tableau.scenario_social.select(0)
	tableau.actualiser_controles_mode()
	village.appliquer_evenements(24, [{"type": "discussion_sociale", "discussion_id": "test-puits",
		"tour": 24, "lieu": "Marché", "participants": [{"nom": "Tomas", "puits": 0.49,
		"contact": 0.3, "informations": ["rumeur:test"]}], "actes": [{"auteur": "Ilse",
		"type": "objection", "texte": "Cela ne départage pas les deux hypothèses."}],
		"preuves": [{"type": "rumeur", "tour": 1, "id": "rumeur:test", "texte": "Le puits serait contaminé."}],
		"avant": 0.49, "apres": 0.51, "facteurs": {"contributions": {"test": 0.2},
		"confiance": 0.35, "objection": 1.0, "resistance": 0.99, "gain": 0.15},
		"incertitude": "La cause reste ouverte."}])
	verifier("objection" in tableau.details_sociaux.text and "49.00" in tableau.details_sociaux.text,
		"discussion et croyance affichées après projection")
	tableau.recevoir({"type": "decision", "suite_sociale": {"discussion_id": "test-puits", "choix": "Marché",
		"justification": "Évite le puits", "motif": "Options modifiées.", "choix_sans": "Puits", "regle_sans": "R0"}})
	verifier("Évite le puits" in tableau.details_sociaux.text, "décision liée affichée")
	tableau.onglets.current_tab = 4
	var reprise: Dictionary = tableau.discussions_sociales["test-puits"].duplicate(true)
	reprise["discussion_id"] = "test-reprise"
	reprise["tour"] = 26
	reprise["reprise"] = {"discussion_id": "test-puits", "tour": 24, "interlocuteur": "Ilse"}
	tableau.recevoir(reprise)
	tableau.afficher_discussion(1)
	verifier(tableau.ouvrir_reprise.visible and "Reprend un échange du tour 24" in tableau.details_sociaux.text,
		"rappel visible avec navigation")
	tableau.ouvrir_reprise.pressed.emit()
	verifier(tableau.historique_social.selected == 0 and "Évite le puits" in tableau.details_sociaux.text,
		"navigation vers l’échange précédent")
	village.appliquer_evenements(27, [{"type": "injection", "id": "rumeur-test", "tour": 27,
		"cible": "puits", "source": "Utilisateur", "contenu": "Un message identifiable",
		"destinataire_id": "Tomas"}])
	var relai: Dictionary = tableau.discussions_sociales["test-puits"].duplicate(true)
	relai["discussion_id"] = "test-relai"
	relai["tour"] = 28
	relai["habitant"] = "Ilse"
	relai["preuves"][0].merge({"provenance": "rumeur-test", "source": "Tomas"})
	relai["facteurs"]["contributions"] = {"rumeur-test": 0.2}
	relai["suite"] = {"causal": true, "choix": "Marché", "justification": "Évite le puits.", "motif": "Puits écarté."}
	relai["formulation"] = {"statut": "ollama", "modele": "qwen-test", "ms": 600}
	village.appliquer_evenements(28, [relai])
	tableau.onglets.current_tab = 5
	verifier(tableau.relais_rumeur.item_count == 1 and "Tomas → Ilse" in tableau.resume_rumeur.text and
		"Décision liée à l’échange" in tableau.resume_rumeur.text, "suivi complet de la rumeur")
	tableau.relais_rumeur.item_selected.emit(0)
	verifier(tableau.onglets.current_tab == 4 and tableau.historique_social.get_selected_metadata() ==
		"test-relai", "navigation du relais vers la discussion")
	verifier("Variante choisie par Ollama" in tableau.details_sociaux.text and
		"qwen-test" in tableau.details_sociaux.text, "latence et origine de la formulation visibles")
	tableau.details_sociaux.text += "\n" + "provenance-tres-longue".repeat(18)
	await process_frame
	await process_frame
	var ecran := root.get_visible_rect()
	var panneau: Rect2 = tableau.panneau.get_global_rect()
	var texte: Rect2 = tableau.details_sociaux.get_global_rect()
	verifier(ecran.grow(1).encloses(panneau) and texte.end.x <= panneau.end.x,
		"la discussion reste dans la largeur du panneau malgré une référence longue")
	verifier(not tableau.courbes.is_visible_in_tree(), "courbes hors de la vue Discussions")
	tableau.onglets.current_tab = 3
	await process_frame
	verifier(tableau.courbes.is_visible_in_tree() and tableau.courbes.get_parent().get_parent() ==
		tableau.onglets.get_tab_control(3), "courbes intégrées au défilement du Bilan")
	tableau.onglets.current_tab = 0
	tableau.effacer()
	verifier(tableau.rumeurs_suivies.is_empty() and tableau.relais_rumeur.item_count == 0, "rumeurs réinitialisées")
	verifier(tableau.discussions_sociales.is_empty(), "historique social effacé entre les runs")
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
	var attendues := {"corvale-001": "regles", "corvale-002": "qwen2.5:1.5b-instruct", "corvale-003": "qwen2.5:3b-instruct"}
	verifier(tableau.configuration().affectations == attendues, "carte envoyée au démarrage")
	verifier(tableau.recapitulatif.text == "Mara · Règles\nTomas · Qwen 1,5B\nIlse · Qwen 3B", "récapitulatif par habitant")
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
	verifier(tableau.configuration().affectations.get("corvale-200") == "qwen2.5:3b-instruct", "identifiant du dernier habitant")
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
	verifier(tableau.historique_social.item_count == 1 and "Noa semblait malade" in tableau.details_sociaux.text,
		"conversation historique visible dans Discussions")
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
