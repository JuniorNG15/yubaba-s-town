extends SceneTree

const ZONE := preload("res://scenes/previews/zone_temoin.tscn")


func _initialize() -> void:
	call_deferred("executer")


func executer() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 2:
		quit(1)
		return
	var debut := Time.get_ticks_usec()
	var zone = ZONE.instantiate()
	root.add_child(zone)
	await RenderingServer.frame_post_draw
	var chargement := (Time.get_ticks_usec()-debut)/1000.0
	var proche := "--proche" in args
	if proche:
		zone.controle_camera.choisir(1)
	await create_timer(2.0).timeout
	var duree := float(args[1])
	var debut_mesure := Time.get_ticks_usec()
	var precedent := debut_mesure
	var valeurs: Array[float] = []
	while Time.get_ticks_usec()-debut_mesure < duree*1000000:
		await process_frame
		var maintenant := Time.get_ticks_usec()
		valeurs.append((maintenant-precedent)/1000.0)
		precedent = maintenant
	valeurs.sort()
	print("ZONE03 " + JSON.stringify({
		"mode": zone.mode_zone, "vue": "proche" if proche else "aerienne",
		"resolution": str(root.size), "rendu": RenderingServer.get_current_rendering_method(),
		"pilote": RenderingServer.get_current_rendering_driver_name(), "chargement_ms": chargement,
		"fps": valeurs.size()*1000000.0/(precedent-debut_mesure),
		"mediane_ms": valeurs[ceili(valeurs.size()*.5)-1], "p95_ms": valeurs[ceili(valeurs.size()*.95)-1],
		"appels": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		"primitives": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
		"objets": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
		"tour": zone.tour, "sir": zone.compter_sir()
	}))
	if args[0] == "-":
		quit()
		return
	var dossier := args[0]
	var vues := [
		["vue_aerienne",Vector3(-4,0,1),-.20,1.03,63],
		["entree",Vector3(-18,1.0,6),.14,.25,13],
		["maison",Vector3(-17,1.7,5),.55,.25,8.6],
		["marche",Vector3(-7,1.4,-3.5),-.35,.28,9.6],
		["riviere",Vector3(10,-.15,10),.38,.51,17],
		["pont",Vector3(7,0,-3),.53,.43,12],
		["vue_immersive",Vector3(-9,1.25,0),.42,.12,10.5],
	]
	zone.masquer_interface(true)
	for v in vues:
		zone.controle_camera.cadre(v[1],v[2],v[3],v[4])
		if not await capturer(dossier,v[0]):
			quit(1)
			return
	if zone.visuels.has(zone.ID_MARA):
		if not zone.en_pause:
			zone.basculer_pause()
		var mara: Node3D = zone.visuels[zone.ID_MARA].personnage
		zone.controle_camera.cadre(mara.position+Vector3.UP,zone.modele_mara.rotation.y+.3,.14,4.3)
		if not await capturer(dossier,"mara"):
			quit(1)
			return
		zone.selection = zone.ID_MARA
		zone.actualiser_details()
	zone.masquer_interface(false)
	zone.controle_camera.cadre(Vector3(-8,1.3,1),.24,.51,24)
	quit(0 if await capturer(dossier,"interface") else 1)


func capturer(dossier: String, nom: String) -> bool:
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	return image != null and image.save_png(dossier.path_join("zone_temoin_"+nom+".png")) == OK
