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
		zone.masquer_interface(args[0]!="lot3")
		for vue in [
			["survol",Vector3(-22,9,-3),.23,.84,86.0],
			["place",Vector3(-13,4.5,4),-.48,.23,16.0],
		]:
			zone.controle_camera.mode = 3
			zone.controle_camera.cadre(vue[1],vue[2],vue[3],vue[4])
			await create_timer(.64).timeout
			await png(args[0]+"_"+vue[0])
	quit(0 if sauvegarde_ok else 1)
