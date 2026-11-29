extends "res://test_architecture.gd"

const RAFFINEMENT := preload("res://scenes/world/yubaba_architecture_r.tscn")
const PLAN_ORIGINE := preload("res://godot/world/plan_urbanisme.gd")


func scene_architecture() -> PackedScene:
	return RAFFINEMENT


func verifier_plan(plan: RefCounted) -> void:
	super.verifier_plan(plan)
	var original := PLAN_ORIGINE.new()
	for z in range(-60,49,3):
		for x in range(-71,52,3):
			var p := Vector2(x+.35,z+.63)
			verifier(plan.profil_chemin(p).distance_to(original.profil_chemin(p))<.002,
				"index des chemins %s" % p)
	var materiaux := {}
	for prototype in root.find_children("Prototype_*","Node3D",true,false):
		for vue in prototype.find_children("*","MeshInstance3D",true,false):
			verifier(vue.mesh.get_surface_count()==1,"surface unique")
			var mat: Material = vue.mesh.surface_get_material(0)
			materiaux[mat.get_instance_id()] = true
	verifier(materiaux.size()==1,"atlas partagé par les trois maisons")
