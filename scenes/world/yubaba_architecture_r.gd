extends "res://scenes/world/yubaba_architecture.gd"

const PLAN_R := preload("res://godot/world/plan_architecture_r.gd")
const SECTEURS_R := preload("res://godot/world/secteurs_architecture_r.gd")
static var materiau_commun: Material


func creer_plan() -> RefCounted:
	secteurs.free()
	secteurs = SECTEURS_R.new()
	return PLAN_R.new()


func ressource_prototype(lettre: String) -> PackedScene:
	return charger(lettre)


static func charger(lettre: String) -> PackedScene:
	return load("res://assets/models/buildings/BLD_Maison_"+lettre+"_05B1R.glb")


static func harmoniser_materiau(modele: Node3D) -> void:
	for vue in modele.find_children("*","MeshInstance3D",true,false):
		if materiau_commun == null:
			materiau_commun = vue.mesh.surface_get_material(0)
		vue.mesh.surface_set_material(0,materiau_commun)


func modele_prototype(lettre: String) -> Node3D:
	var modele := super.modele_prototype(lettre)
	harmoniser_materiau(modele)
	return modele
