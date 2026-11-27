extends SceneTree

const PAIRES := {"Maison": [1, 9, 6.8, 1.95], "Marche": [2, 10, 6.6, 1.63], "Mara": [3, 11, 3.15, 0.97]}
var atelier


func _initialize() -> void:
	call_deferred("executer")


func executer() -> void:
	var args := OS.get_cmdline_user_args()
	atelier = load("res://scenes/previews/asset_showcase.tscn").instantiate()
	root.add_child(atelier)
	if atelier.plateau.get_child_count() != 3:
		quit(1)
		return
	await create_timer(2).timeout
	var duree := float(args[1]) if args.size() > 1 else 9.0
	var debut := Time.get_ticks_usec()
	var dernier := debut
	var intervalles: Array[float] = []
	while Time.get_ticks_usec() - debut < duree * 1000000.0:
		await process_frame
		var maintenant := Time.get_ticks_usec()
		intervalles.append((maintenant-dernier)/1000.0)
		dernier = maintenant
	intervalles.sort()
	print("STABILITE " + JSON.stringify({"images": intervalles.size(), "duree_s": (dernier-debut)/1e6,
		"fps": intervalles.size()*1e6/(dernier-debut), "p95_ms": intervalles[ceili(intervalles.size()*.95)-1],
		"appels": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		"moteur": RenderingServer.get_current_rendering_method(), "pilote": RenderingServer.get_current_rendering_driver_name(),
		"resolution": str(root.size)}))
	if args.is_empty() or args[0] == "-":
		quit()
		return
	var repertoire := args[0]
	var general: Image = await capture()
	if general == null or general.save_png(repertoire.path_join("Atelier_V2.png")) != OK:
		quit(1)
		return
	for couche in atelier.get_children():
		if couche is CanvasLayer:
			couche.hide()
	var taille := Vector2i(480, 300)
	for nom in PAIRES:
		var valeurs: Array = PAIRES[nom]
		var planche := Image.create_empty(taille.x*5, taille.y*2, false, Image.FORMAT_RGBA8)
		for version in range(2):
			atelier.afficher(valeurs[version])
			if atelier.plateau.get_child_count() != 1:
				quit(1)
				return
			for i in range(5):
				cadrer([0.0, PI/2, PI, .62, .24][i], .14, valeurs[2]*(0.53 if i == 4 else 1.0), valeurs[3]*(1.45 if i == 4 else 1.0))
				if not await ajouter(planche, taille, Vector2i(i,version)):
					quit(1)
					return
		if planche.save_png(repertoire.path_join(nom + "_V1-V2.png")) != OK:
			quit(1)
			return
	atelier.afficher(11)
	var lecteur: AnimationPlayer = atelier.lecteurs[0]
	if not lecteur.has_animation("Walk"):
		quit(1)
		return
	cadrer(1.1, .06, 3.2, .96)
	var poses := Image.create_empty(taille.x*4, taille.y*2, false, Image.FORMAT_RGBA8)
	lecteur.play("Walk")
	lecteur.advance(0)
	for i in range(8):
		lecteur.seek(lecteur.get_animation("Walk").length*i/8.0, true)
		lecteur.pause()
		if not await ajouter(poses, taille, Vector2i(i%4, floori(i/4.0))):
			quit(1)
			return
	quit(0 if poses.save_png(repertoire.path_join("Mara_Walk_V2.png")) == OK else 1)


func cadrer(angle: float, elevation: float, distance: float, hauteur: float) -> void:
	atelier.azimut = angle
	atelier.elevation = elevation
	atelier.distance = distance
	atelier.cible = Vector3(0, hauteur, 0)
	atelier.cadrer()


func capture() -> Image:
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()


func ajouter(planche: Image, taille: Vector2i, case_image: Vector2i) -> bool:
	var image: Image = await capture()
	if image == null:
		return false
	image.convert(Image.FORMAT_RGBA8)
	image.resize(taille.x, taille.y, Image.INTERPOLATE_LANCZOS)
	planche.blit_rect(image, Rect2i(Vector2i.ZERO, taille), case_image*taille)
	return true
