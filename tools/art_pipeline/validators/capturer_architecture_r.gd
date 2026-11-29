extends "res://tools/art_pipeline/validators/observer_vallee.gd"

const ATELIER := preload("res://scenes/previews/atelier_architecture.tscn")
const ATELIER_R := preload("res://scenes/previews/atelier_architecture_r.tscn")
const MARA := preload("res://assets/models/characters/CHR_Mara_02.glb")
const POINTS := [
	["face",Vector3(0,2.0,0),Vector3(0,4.1,22)],
	["arriere",Vector3(0,2.0,0),Vector3(0,4.1,-22)],
	["trois_quarts",Vector3(0,2.0,0),Vector3(9.8,7.9,22)],
	["silhouettes",Vector3(0,2.25,0),Vector3(0,2.35,26)],
	["materiaux",Vector3(-6.13,2.83,.39),Vector3(-3.2,4.22,5.63)],
	["hauteur_habitant",Vector3(.55,1.83,.6),Vector3(3,1.67,7.1)],
]


func executer() -> void:
	dossier = "res://docs/refonte_3d/previews_05b1r"
	var images := {}
	for scene in [ATELIER,ATELIER_R]:
		var atelier: Node3D = scene.instantiate()
		root.add_child(atelier)
		var mara := MARA.instantiate() as Node3D
		mara.position = Vector3(0,0,2.8)
		atelier.add_child(mara)
		for vue in POINTS:
			mara.visible = vue[0]=="hauteur_habitant"
			atelier.cadrer(vue[1],vue[2])
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			if scene == ATELIER:
				images[vue[0]] = image
			else:
				sauvegarde_ok = image.save_png(dossier.path_join(vue[0]+".png"))==OK and sauvegarde_ok
				comparer(images[vue[0]],image,vue[0]+"_avant_apres")
		mara.hide()
		for i in range(3):
			var x := (i-1)*6.7
			atelier.cadrer(Vector3(x,2.03,0),Vector3(x+(-4.9 if i==0 else 4.0),3.15,.95))
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			var nom: String = "profil_"+["A","B","C"][i]
			if scene == ATELIER:
				images[nom] = image
			else:
				comparer(images[nom],image,nom+"_avant_apres")
		root.remove_child(atelier)
		atelier.queue_free()
	zone = ARCHITECTURE_R.instantiate()
	root.add_child(zone)
	zone.masquer_interface(true)
	for vue in [
		["integration_haut",Vector3(-34,9,-15),.38,.41,27.0],
		["integration_bas",Vector3(-13,5,8),1.10,.34,19.0],
	]:
		zone.controle_camera.mode = 3
		zone.controle_camera.cadre(vue[1],vue[2],vue[3],vue[4])
		await create_timer(.65).timeout
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		sauvegarde_ok = image.save_png(dossier.path_join(vue[0]+".png"))==OK and sauvegarde_ok
	root.remove_child(zone)
	zone.queue_free()
	zone = ARCHITECTURE_R.instantiate()
	zone.afficher_prototypes = false
	root.add_child(zone)
	zone.masquer_interface(true)
	zone.controle_camera.mode = 3
	zone.controle_camera.cadre(Vector3(-34,7,-9),.63,.26,20.0)
	await create_timer(.65).timeout
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	sauvegarde_ok = image.save_png(dossier.path_join("talus.png"))==OK and sauvegarde_ok
	var ancien := Image.load_from_file("res://docs/refonte_3d/previews_05b1/vallee_terrasses_corrigees.png")
	comparer(ancien,image,"talus_avant_apres")
	print("ARCHITECTURE_R_CAPTURES ",sauvegarde_ok)
	quit(0 if sauvegarde_ok else 1)


func comparer(avant: Image,apres: Image,nom: String) -> void:
	var taille := apres.get_size()
	avant.resize(taille.x,taille.y)
	avant.convert(apres.get_format())
	var planche := Image.create_empty(taille.x*2,taille.y,false,apres.get_format())
	var rect := Rect2i(Vector2i.ZERO,taille)
	planche.blit_rect(avant,rect,Vector2i.ZERO)
	planche.blit_rect(apres,rect,Vector2i(taille.x,0))
	sauvegarde_ok = planche.save_png(dossier.path_join(nom+".png"))==OK and sauvegarde_ok
