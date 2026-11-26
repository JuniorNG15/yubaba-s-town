extends SceneTree

const Village = preload("res://node_3d.gd")
const Etat = preload("res://godot/core/presentation_state.gd")
const Flux = preload("res://godot/core/event_stream.gd")
const RUN := "7a4df63c-5c2e-423e-bbff-e067c2dcaf93"
const JOURNAL := "res://data/runs/" + RUN + "/events.jsonl"

var echecs := 0


func _initialize() -> void:
	call_deferred("tester")


func verifier(ok: bool, message: String) -> void:
	if not ok:
		echecs += 1
		push_error(message)


func tester() -> void:
	var village := Village.new()
	root.add_child(village)
	village.set_process(false)
	village.run_filtre = RUN
	var lignes := FileAccess.get_file_as_string(JOURNAL).split("\n", false)
	if lignes.size() != 494:
		push_error("Archive locale absente ou inattendue")
		quit(1)
		return
	tester_validation(lignes[0])
	await tester_tcp(village, lignes[1])
	for index in range(1, lignes.size()):
		village.ajouter_evenement(lignes[index])
	village.appliquer_tour(0)
	verifier(village.habitants.is_empty() and not village.lecture.fin_disponible(), "La séquence 0 est obligatoire")
	village.ajouter_evenement(lignes[0])
	village.ajouter_evenement(lignes[0])
	verifier(village.ids_recus.size() == 494, "Le doublon ne modifie pas le flux")
	verifier(village.lecture.prochaine_sequence == 494, "Le curseur absorbe les séquences déjà reçues")
	var attendu := construire_reference(lignes)
	for repetition in range(2):
		for t in range(11):
			village.appliquer_tour(t)
			verifier(snapshot(village) == attendu[t], "Projection au tour %d, lecture %d" % [t, repetition + 1])
			var point: Dictionary = village.tableau.courbes.points[t]
			verifier(Etat.normaliser_sir(point) == village.compter_sir(), "Courbe SIR au tour %d" % t)
			if t == 0:
				village.basculer_pause()
				verifier(village.lecture.prochain_tour(10.0, false) == -1, "Pause de la lecture")
				village.basculer_pause()
				verifier(village.lecture.prochain_tour(1.5, false) == 1, "Reprise de la lecture")
		verifier(village.compter_sir() == village.fin_run["sir"], "L'égalité directe des dictionnaires SIR est préservée")
		verifier(village.lecture.fin_disponible() and village.tableau.courbes.points.size() == 11, "Fin et courbes après rejeu")
		verifier(village.visuels["corvale-006"].corps.material_override == village.visuels["corvale-007"].corps.material_override, "Matériau de guérison partagé")
		verifier(village.visuels["corvale-006"].corps.material_override.albedo_color == village.COULEURS["R"], "La guérison actualise la couleur")
		var visu = village.visuels["corvale-006"]
		village.selectionner_habitant(village.camera.unproject_position(visu.personnage.global_position + Vector3.UP))
		verifier(village.habitants.has(village.selection) and village.panneau_details.visible, "Sélection par identifiant et fiche visible")
		village.redemarrer()
		await process_frame
	verifier(Etat.normaliser_sir({"S": 5.1, "I": 0, "R": 2}).is_empty(), "Un compte fractionnaire est rejeté")
	village.changer_run("nouveau")
	village.ajouter_evenement(lignes[0])
	verifier(village.ids_recus.is_empty() and village.habitants.is_empty() and village.lecture.prochaine_sequence == 0, "Le changement de run réinitialise le flux et filtre le précédent")
	village.queue_free()
	print("TEST_PHASE01 echecs=%d tours_compares=22" % echecs)
	quit(0 if echecs == 0 else 1)


func tester_validation(ligne: String) -> void:
	var objet := ligne.strip_edges()
	verifier(Flux.decoder(objet.left(objet.length() - 1)).is_empty(), "Un JSON incomplet est rejeté")
	var brut: Dictionary = JSON.parse_string(ligne)
	brut["tour"] = 1
	verifier(Flux.decoder(JSON.stringify(brut)).is_empty(), "Un tour incohérent est rejeté")
	brut["tour"] = 0
	brut["payload"]["agent_id"] = "autre"
	verifier(Flux.decoder(JSON.stringify(brut)).is_empty(), "Le payload ne peut pas remplacer l'identité")
	var projection := Etat.new()
	projection.appliquer({"type": "init", "agent_id": "a", "habitant": "Même nom"}, 0)
	projection.appliquer({"type": "init", "agent_id": "b", "habitant": "Même nom"}, 0)
	projection.appliquer({"type": "contamination", "agent_id": "a", "habitant": "Même nom"}, 1)
	verifier(projection.habitants["a"].etat == "I" and projection.habitants["b"].etat == "S", "Les homonymes restent distincts")


func tester_tcp(village: Node3D, ligne: String) -> void:
	var serveur := TCPServer.new()
	if serveur.listen(0, "127.0.0.1") != OK:
		verifier(false, "Serveur de test local")
		return
	var flux = village.flux
	flux.port = serveur.get_local_port()
	flux.connecter()
	var client := await accepter(serveur, flux)
	if client == null:
		verifier(false, "Connexion TCP initiale")
		return
	var octets := (ligne + "\n").to_utf8_buffer()
	var milieu := octets.find(195) + 1
	client.put_data(octets.slice(0, milieu))
	for i in range(120):
		flux.lire(0)
		if flux.tampon.size() == milieu:
			break
		await process_frame
	verifier(village.ids_recus.is_empty() and flux.tampon.size() == milieu, "Le fragment UTF-8 n'est pas interprété")
	client.put_data(octets.slice(milieu))
	for i in range(120):
		flux.lire(0)
		if not village.ids_recus.is_empty():
			break
		await process_frame
	verifier(village.ids_recus.size() == 1 and village.evenements_par_tour[0][0]["role"] == "commerçant", "Accents du JSON Lines sur TCP")
	client.put_data(octets.slice(0, milieu))
	client.disconnect_from_host()
	var second: StreamPeerTCP
	for i in range(120):
		flux.lire(2.1)
		if serveur.is_connection_available():
			second = serveur.take_connection()
			break
		await process_frame
	if second == null:
		verifier(false, "Reconnexion TCP")
		return
	verifier(flux.tampon.is_empty(), "Le fragment restant est jeté à la reconnexion")
	second.put_data(octets)
	for i in range(20):
		flux.lire(0)
		await process_frame
	verifier(village.ids_recus.size() == 1 and village.evenements_par_tour[0].size() == 1, "Déduplication conservée à la reconnexion")
	second.disconnect_from_host()
	serveur.stop()


func accepter(serveur: TCPServer, flux: RefCounted) -> StreamPeerTCP:
	for i in range(120):
		flux.lire(0)
		if serveur.is_connection_available():
			return serveur.take_connection()
		await process_frame
	return null


func construire_reference(lignes: PackedStringArray) -> Array:
	var profils := {}
	var fermes := {}
	var dialogues := []
	var indicateurs := {}
	var resultat := []
	for ligne in lignes:
		var e: Dictionary = JSON.parse_string(ligne)
		var p: Dictionary = e["payload"]
		var id: String = e["agent_id"]
		match e["event_type"]:
			"init":
				profils[id] = [p["habitant"], p["role"], p["quartier"], p["lieu"], p["etat"], p["confiance"], p["croyance_puits"], p["croyance_contact"], "(aucune décision encore)", "", [], p["strategie_agent"], p["modele_prevu"]]
			"deplacement":
				profils[id][3] = p["vers"]
			"contamination", "guerison":
				profils[id][4] = "I" if e["event_type"] == "contamination" else "R"
			"confiance":
				profils[id][5] = p["valeur"]
			"croyance":
				profils[id][6 if p["cible"] == "puits" else 7] = p["valeur"]
			"decision":
				profils[id][8] = p["regle"]
				profils[id][9] = p["detail"]
			"souvenir":
				var souvenirs: Array = profils[id][10]
				souvenirs.append("Tour %d : %s" % [int(p["tour"]), p["detail"]])
				if souvenirs.size() > 3:
					souvenirs.pop_front()
			"mesure":
				if p["action"] == "fermeture":
					fermes[p["lieu"]] = true
				else:
					fermes.erase(p["lieu"])
			"conversation":
				dialogues.append([p["avec"], p["habitant"], p["texte"], p["reponse"], p["accepte"]])
			"indicateurs":
				indicateurs = p
			"tour_fin":
				resultat.append([profils.duplicate(true), fermes.duplicate(), dialogues.duplicate(), resume_indicateurs(indicateurs)])
				dialogues.clear()
	return resultat


func snapshot(village: Node3D) -> Array:
	var profils := {}
	var dialogues := []
	for id in village.habitants:
		var h = village.habitants[id]
		profils[id] = [h.nom, h.role, h.quartier, h.lieu, h.etat, h.confiance, h.croyance_puits, h.croyance_contact, h.regle, h.detail, Array(h.souvenirs), h.strategie, h.modele_prevu]
	for c in village.conv_tour:
		dialogues.append([c["a"], c["b"], c["texte"], c["reponse"], c["ok"]])
	for lieu in village.batiments:
		var marque: Label3D = village.get_node(lieu).get_node("MarqueFermeture")
		verifier(marque.visible == village.lieux_fermes.has(lieu), "Marque de fermeture " + lieu)
	return [profils, village.lieux_fermes, dialogues, resume_indicateurs(village.presentation.indicateurs)]


func resume_indicateurs(e: Dictionary) -> Array:
	return [int(e["tour"]), Etat.normaliser_sir(e), e["accord"], e["exactitude"]]
