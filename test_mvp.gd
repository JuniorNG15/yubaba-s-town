extends "res://test_urbanisme.gd"

const MVP := preload("res://scenes/world/yubaba_mvp.tscn")


func instancier_vallee() -> Node3D:
	var scene := MVP.instantiate()
	scene.ready.connect(func() -> void:
		var decor := scene.get_node("PrévisualisationUrbanisme")
		for id in ["H02","H03","H04","H05","H06","H07","H08"]:
			verifier(decor.has_node("Prototype_"+id),"habitation "+id)
		for id in ["M02","M03","M04"]:
			verifier(decor.has_node("Étal_"+id),"marché "+id)
		verifier(scene.destinations.size()==6,"registre historique")
	)
	return scene
