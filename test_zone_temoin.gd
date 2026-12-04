extends SceneTree

const RUN := "7a4df63c-5c2e-423e-bbff-e067c2dcaf93"
const ZONE := preload("res://scenes/previews/zone_temoin.tscn")


func _initialize() -> void:
	call_deferred("tester")


func tester() -> void:
	var zone = ZONE.instantiate()
	zone.run_filtre = RUN
	root.add_child(zone)
	zone.set_process(false)
	var historique = load("res://scenes/archives/village_historique.tscn").instantiate()
	historique.run_filtre = RUN
	root.add_child(historique)
	historique.set_process(false)
	for ligne in FileAccess.get_file_as_string("res://data/runs/" + RUN + "/events.jsonl").split("\n", false):
		zone.ajouter_evenement(ligne)
		historique.ajouter_evenement(ligne)
	if zone.ids_recus.size() != 494:
		quit(1)
		return
	var marche: Node3D = zone.get_node("Marché")
	var maison: Node3D = zone.get_node("Maison")
	var ok: bool = marche.find_child("Arrival", true, false) != null and maison.find_child("Arrival", true, false) != null
	var fermeture: Label3D = marche.get_node("MarqueFermeture")
	var a_ferme := false
	for t in range(11):
		zone.appliquer_tour(t)
		historique.appliquer_tour(t)
		ok = ok and projection(zone) == projection(historique)
		a_ferme = a_ferme or fermeture.visible
		ok = ok and (fermeture.visible == zone.lieux_fermes.has("Marché"))
	ok = ok and a_ferme and not fermeture.visible
	ok = ok and zone.tour == 10 and zone.habitants.size() == 7 and zone.tableau.courbes.points.size() == 11
	ok = ok and zone.compter_sir() == {"S": 5, "I": 0, "R": 2}
	var mara: Node3D = zone.visuels["corvale-001"].personnage
	var joueur: AnimationPlayer = mara.find_children("*", "AnimationPlayer", true, false)[0]
	ok = ok and joueur.has_animation("Idle") and joueur.has_animation("Walk")
	var molette := InputEventMouseButton.new()
	molette.pressed = true
	molette.button_index = MOUSE_BUTTON_WHEEL_UP
	zone._unhandled_input(molette)
	ok = ok and zone.controle_camera.distance < 63.0
	var retour := InputEventKey.new()
	retour.pressed = true
	retour.keycode = KEY_HOME
	zone._unhandled_input(retour)
	ok = ok and is_equal_approx(zone.controle_camera.distance, 63.0)
	zone.controle_camera.choisir(2)
	zone.controle_camera.actualiser(1.0,mara)
	ok = ok and zone.controle_camera.cible.is_equal_approx(mara.global_position + Vector3.UP*1.15)
	var trajet: PackedVector3Array = zone.navigation.trajet(Vector3(1,0,-3),Vector3(15,0,-3))
	ok = ok and Array(trajet).any(func(p: Vector3) -> bool: return absf(p.x-zone.terrain.rive(-3)) < 1.1 and absf(p.z+3) < 1.3 and is_equal_approx(p.y,.16))
	ok = ok and zone.navigation.trajet(Vector3.ZERO,Vector3(100,0,100)).is_empty()
	zone.basculer_pause()
	var p: Vector3 = mara.position
	zone._process(.1)
	ok = ok and mara.position == p and joueur.speed_scale == 0
	zone.basculer_pause()
	zone._process(.1)
	ok = ok and joueur.speed_scale > 0
	zone.redemarrer()
	zone.appliquer_tour(0)
	ok = ok and zone.visuels["corvale-001"].personnage.has_node("MaraV2")
	var visuel = zone.visuels["corvale-001"]
	zone.dialogue_restant = 1.0
	zone._process(.05)
	ok = ok and zone.animation_mara.current_animation == "Talk"
	visuel.cible += Vector3.FORWARD * 1.3
	zone._process(.05)
	ok = ok and zone.animation_mara.current_animation == "Walk"
	zone.tableau.commandes_autorisees = false
	zone.tableau.envoyer("start", {"tours": 1})
	ok = ok and zone.tableau.action.is_empty()
	zone.changer_run("autre")
	ok = ok and zone.visuels.is_empty() and zone.routes.is_empty() and zone.habitants.is_empty()
	print("TEST_ZONE_TEMOIN ", "OK" if ok else "ECHEC")
	quit(0 if ok else 1)


func projection(village: Node3D) -> Array:
	var agents := {}
	for id in village.habitants:
		var h = village.habitants[id]
		agents[id] = [h.nom,h.role,h.quartier,h.lieu,h.etat,h.confiance,h.croyance_puits,h.croyance_contact,h.regle,h.detail,h.souvenirs.duplicate()]
	return [agents,village.lieux_fermes,village.conv_tour,village.compter_sir(),village.presentation.courbes]
