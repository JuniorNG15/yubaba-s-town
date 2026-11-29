extends "res://tools/art_pipeline/validators/observer_vallee.gd"

const ATELIER := preload("res://scenes/previews/atelier_architecture.tscn")
const MARA := preload("res://assets/models/characters/CHR_Mara_02.glb")


func executer() -> void:
	dossier = "res://docs/refonte_3d/previews_05b1"
	var atelier := ATELIER.instantiate()
	root.add_child(atelier)
	for vue in [
		["maisons_face",Vector3(0,1.9,0),Vector3(0,4.1,25.0)],
		["maisons_arriere",Vector3(0,1.9,0),Vector3(0,4.1,-25.0)],
		["maisons_trois_quarts",Vector3(0,1.9,0),Vector3(11,8.1,23.0)],
		["silhouettes",Vector3(0,2.2,0),Vector3(.0,2.4,31.0)],
		["materiaux",Vector3(-6.2,2.8,.35),Vector3(-3.3,4.1,5.45)],
	]:
		atelier.cadrer(vue[1],vue[2])
		await png(vue[0])
	var personnage := MARA.instantiate() as Node3D
	personnage.position = Vector3(.0,0,2.8)
	atelier.add_child(personnage)
	atelier.cadrer(Vector3(.55,1.85,.6),Vector3(3,1.67,7.1))
	await png("hauteur_habitant")
	root.remove_child(atelier)
	atelier.queue_free()
	zone = ARCHITECTURE.instantiate()
	root.add_child(zone)
	zone.masquer_interface(true)
	for vue in [
		["integration_haut",Vector3(-34,9,-15),.38,.41,27.0],
		["integration_bas",Vector3(-13,5,8),1.10,.34,19.0],
	]:
		zone.controle_camera.mode = 3
		zone.controle_camera.cadre(vue[1],vue[2],vue[3],vue[4])
		await create_timer(.6).timeout
		await png(vue[0])
	quit(0 if sauvegarde_ok else 1)
