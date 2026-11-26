extends SceneTree

const PRINCIPAUX := ["BLD_House_01", "BLD_Market_01", "CHR_Mara_01"]
var atelier


func _initialize() -> void:
	call_deferred("produire")


func produire() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1:
		push_error("Indiquer un dossier de sortie après --")
		quit(1)
		return
	var sortie := args[0]
	atelier = load("res://scenes/previews/asset_showcase.tscn").instantiate()
	root.add_child(atelier)
	var taille: Vector2i = root.size
	await create_timer(2.0).timeout
	var mesure := await mesurer()
	print("ATELIER " + JSON.stringify(mesure))
	var image_atelier: Image = await capture()
	if image_atelier == null or image_atelier.save_png(sortie.path_join("atelier.png")) != OK:
		quit(1)
		return
	# Contact sheets use a clean view of the same actual models.
	for enfant in atelier.get_children():
		if enfant is CanvasLayer:
			enfant.hide()
	for index in range(1, 9):
		atelier.afficher(index)
		if atelier.plateau.get_child_count() != 1:
			push_error("GLB absent ou illisible pour l’entrée %d" % index)
			quit(1)
			return
		var modele: Node3D = atelier.plateau.get_child(0)
		var resultat := inspecter(modele)
		print("IMPORT " + JSON.stringify(resultat))
		if index > PRINCIPAUX.size():
			continue
		var boite: AABB = resultat["aabb"]
		var planche := Image.create_empty(taille.x * 3, taille.y * 2, false, Image.FORMAT_RGBA8)
		for i in range(6):
			atelier.cible = boite.get_center()
			atelier.azimut = [0.0, PI / 2, 0.64, PI, 0.3, -0.62][i]
			atelier.elevation = 0.13 if i != 5 else 0.61
			atelier.distance = maxf(boite.size.x, boite.size.y) * (0.94 if i == 4 else 1.95)
			if i == 4:
				atelier.cible.y += boite.size.y * 0.26
			atelier.cadrer()
			var vue: Image = await capture()
			if vue == null:
				quit(1)
				return
			vue.convert(Image.FORMAT_RGBA8)
			planche.blit_rect(vue, Rect2i(Vector2i.ZERO, taille), Vector2i((i % 3) * taille.x, (i / 3) * taille.y))
		if planche.save_png(sortie.path_join(PRINCIPAUX[index - 1] + ".png")) != OK:
			quit(1)
			return
		if index == 3 and atelier.clips.item_count > 1:
			var poses := Image.create_empty(taille.x * (atelier.clips.item_count - 1), taille.y, false, Image.FORMAT_RGBA8)
			atelier.cible = boite.get_center()
			atelier.azimut = 0.55
			atelier.elevation = 0.10
			atelier.distance = boite.size.y * 1.7
			atelier.cadrer()
			for clip in range(1, atelier.clips.item_count):
				atelier.jouer(clip)
				var source: Array = atelier.clips.get_item_metadata(clip)
				var lecteur: AnimationPlayer = source[0]
				lecteur.advance(0)
				lecteur.seek(lecteur.get_animation(source[1]).length * 0.48, true)
				lecteur.pause()
				var pose: Image = await capture()
				if pose == null:
					quit(1)
					return
				pose.convert(Image.FORMAT_RGBA8)
				poses.blit_rect(pose, Rect2i(Vector2i.ZERO, taille), Vector2i((clip - 1) * taille.x, 0))
			if poses.save_png(sortie.path_join("CHR_Mara_01-poses.png")) != OK:
				quit(1)
				return
	quit()


func mesurer() -> Dictionary:
	var durees: Array[float] = []
	var debut := Time.get_ticks_usec()
	var precedent := debut
	while Time.get_ticks_usec() - debut < 8000000:
		await process_frame
		var maintenant := Time.get_ticks_usec()
		durees.append((maintenant - precedent) / 1000.0)
		precedent = maintenant
	durees.sort()
	return {"fps": durees.size() * 1000000.0 / (precedent - debut),
		"p95_ms": durees[ceili(durees.size() * 0.95) - 1], "images": durees.size(), "taille": str(root.size),
		"rendu": RenderingServer.get_current_rendering_method(), "pilote": RenderingServer.get_current_rendering_driver_name()}


func capture() -> Image:
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()


func inspecter(modele: Node3D) -> Dictionary:
	var boite := AABB()
	var surfaces := 0
	var triangles := 0
	for instance in modele.find_children("*", "MeshInstance3D", true, false):
		var locale: AABB = instance.global_transform * instance.get_aabb()
		boite = locale if surfaces == 0 else boite.merge(locale)
		for surface in range(instance.mesh.get_surface_count()):
			var tableau: Array = instance.mesh.surface_get_arrays(surface)
			var indices = tableau[Mesh.ARRAY_INDEX]
			var sommets = tableau[Mesh.ARRAY_VERTEX]
			triangles += floori((sommets.size() if indices == null or indices.is_empty() else indices.size()) / 3.0)
			surfaces += 1
	var reperes := {}
	for nom in ["Entrance", "Arrival", "Waiting", "Closure"]:
		var noeud := modele.find_child(nom)
		if noeud is Node3D:
			reperes[nom] = str(noeud.position)
	return {"modele": modele.name, "aabb": boite, "triangles": triangles, "surfaces": surfaces, "ancres": reperes}
