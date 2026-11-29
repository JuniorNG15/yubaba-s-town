extends "res://tools/art_pipeline/validators/capturer_urbanisme.gd"


func executer() -> void:
	dossier = "res://docs/refonte_3d/previews_05b1"
	zone = URBANISME.instantiate()
	root.add_child(zone)
	zone.masquer_interface(true)
	await cadrage(zone,CADRES[0])
	await png("parcelles_corrigees")
	await cadrage(zone,CADRES[5])
	await png("terrasses_corrigees")
	var avant := Image.load_from_file("res://docs/refonte_3d/previews_05a/vallee_terrasses_soutenements.png")
	var apres := Image.load_from_file(dossier.path_join("vallee_terrasses_corrigees.png"))
	var taille := apres.get_size()
	avant.resize(taille.x,taille.y)
	avant.convert(apres.get_format())
	var montage := Image.create_empty(taille.x*2,taille.y,false,apres.get_format())
	montage.blit_rect(avant,Rect2i(Vector2i.ZERO,taille),Vector2i.ZERO)
	montage.blit_rect(apres,Rect2i(Vector2i.ZERO,taille),Vector2i(taille.x,0))
	quit(0 if sauvegarde_ok and montage.save_png(dossier.path_join("terrasses_avant_apres.png"))==OK else 1)
