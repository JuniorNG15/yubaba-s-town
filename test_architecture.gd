extends "res://test_urbanisme.gd"

const ARCHITECTURE := preload("res://scenes/world/yubaba_architecture.tscn")


func instancier_vallee() -> Node3D:
	var scene := scene_architecture().instantiate()
	scene.ready.connect(func() -> void:
		verifier(scene.destinations.size()==6,"registre métier à six destinations")
		var racine := scene.get_node("PrévisualisationUrbanisme")
		for code in ["H04","H05","H08"]:
			var modele := racine.get_node_or_null("Prototype_"+code)
			verifier(modele != null and modele.find_child("Entrance",true,false)!=null and
				modele.find_child("Arrival",true,false)!=null,"ancres du prototype "+code)
			if modele == null:
				continue
			var arrivee: Vector3 = modele.find_child("Arrival",true,false).global_position
			verifier(absf(arrivee.y-scene.sol_maillage(Vector2(arrivee.x,arrivee.z)))<.85,"raccord du seuil "+code)
	)
	return scene


func scene_architecture() -> PackedScene:
	return ARCHITECTURE
