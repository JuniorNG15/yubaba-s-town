extends "res://test_urbanisme.gd"

const MVP := preload("res://scenes/world/yubaba_mvp.tscn")
var groupe_anime_verifie := false


func instancier_vallee() -> Node3D:
	var scene := MVP.instantiate()
	scene.ready.connect(func() -> void:
		if scene.habitants.is_empty():
			scene.actualiser_interface()
			verifier(scene.choix_habitant.item_count == 1 and scene.choix_habitant.selected == 0,
				"sélecteur initialisé au repos")
		var decor := scene.get_node("PrévisualisationUrbanisme")
		for id in ["H02","H03","H04","H05","H06","H07","H08"]:
			verifier(decor.has_node("Prototype_"+id),"habitation "+id)
		for id in ["M02","M03","M04"]:
			verifier(decor.has_node("Étal_"+id),"marché "+id)
		verifier(scene.destinations.size()==6,"registre historique")
		scene.controle_camera.cadre(Vector3(-34,9,-7),PI,.10,13)
		scene.controle_camera.mode = 3
		scene.camera.position = Vector3(-34,9,-21)
		scene.eviter_facades()
		verifier(scene.camera.position.z > -11.0,"caméra arrêtée avant la Maison")
		scene.controle_camera.choisir(0)
	)
	scene.evenement_applique.connect(func(_evenement: Dictionary) -> void:
		if not groupe_anime_verifie and scene.acteurs.size()==6:
			groupe_anime_verifie = true
			for id in scene.acteurs:
				var animation: AnimationPlayer = scene.acteurs[id].animation
				verifier(animation.has_animation("Idle") and animation.has_animation("Walk") and animation.has_animation("Talk"),
					"animations "+id)
			verifier(scene.visuels.has(scene.ID_MARA),"Mara dans le groupe")
	)
	return scene


func verifier_plan(plan: RefCounted) -> void:
	super.verifier_plan(plan)
	verifier(groupe_anime_verifie,"sept habitants rendus avec leur modèle animé")
	var valide := 0
	for noeud in root.find_children("ActeurAnime","Node3D",true,false):
		if noeud.is_queued_for_deletion() or noeud.get_parent().is_queued_for_deletion():
			continue
		var animations := noeud.find_children("*","AnimationPlayer",true,false)
		if not animations.is_empty() and animations[0].has_animation("Idle") and animations[0].has_animation("Walk") and animations[0].has_animation("Talk"):
			valide += 1
	# Le test de rejeu efface le run avant cette vérification. L’instanciation est contrôlée séparément.
	verifier(valide==0,"nettoyage des acteurs au changement de run")
	var horloge := preload("res://godot/core/turn_controller.gd").new()
	horloge.evenements_par_tour = {0:[{}],1:[{}]}
	horloge.prendre(0)
	horloge.vitesse_lecture = 2.0
	verifier(horloge.prochain_tour(.76,false)==1,"vitesse de projection")
	horloge.en_pause = true
	verifier(horloge.prochain_tour(2.0,false)==-1,"pause à vitesse accélérée")
