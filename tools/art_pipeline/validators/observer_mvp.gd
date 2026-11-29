extends "res://tools/art_pipeline/validators/observer_vallee.gd"

const MVP := preload("res://scenes/world/yubaba_mvp.tscn")


func executer() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		quit(1)
		return
	dossier = "res://docs/mvp/previews"
	var debut := Time.get_ticks_usec()
	zone = MVP.instantiate()
	root.add_child(zone)
	await RenderingServer.frame_post_draw
	print("MVP ", JSON.stringify({"rendu": RenderingServer.get_current_rendering_method(),
		"premier_affichage_ms": (Time.get_ticks_usec()-debut)*.001,"resolution": str(root.size)}))
	if args[0]=="mesure":
		await create_timer(1.0).timeout
		for i in [0,8,3,9,10]:
			await mesurer(i,5.0)
	else:
		var avec_interface := args[0] in ["lot3","lot4"]
		zone.masquer_interface(not avec_interface)
		if avec_interface:
			for tour in range(4):
				zone.appliquer_tour(tour)
			zone.selection = "corvale-003"
			zone.actualiser_details()
			zone.basculer_pause()
		for vue in [
			["survol",Vector3(-22,9,-3),.23,.84,86.0],
			["place",Vector3(-13,4.5,4),-.48,.23,16.0],
		]:
			if args[0]=="lot2" or (avec_interface and vue[0]=="survol"):
				continue
			zone.controle_camera.mode = 3
			zone.controle_camera.cadre(vue[1],vue[2],vue[3],vue[4])
			await create_timer(.64).timeout
			await png(args[0]+"_"+vue[0])
		if args[0]=="lot2":
			zone.set_process(false)
			zone.appliquer_tour(0)
			var ids: Array = zone.visuels.keys()
			ids.sort()
			for i in range(ids.size()):
				var p := Vector2(-18.9+i*1.47,24.0)
				var acteur: Node3D = zone.visuels[ids[i]].personnage
				acteur.position = Vector3(p.x,zone.terrain.hauteur(p.x,p.y),p.y)
				for enfant in acteur.get_children():
					if enfant.name in ["MaraV2","ActeurAnime"]:
						enfant.rotation.y = 0
					elif enfant is Label3D:
						enfant.visible = enfant.name!="EtatSIR"
			zone.controle_camera.cadre(Vector3(-14.49,5.15,24.0),.02,.14,11.3)
			await png("lot2_habitants")
	quit(0 if sauvegarde_ok else 1)
