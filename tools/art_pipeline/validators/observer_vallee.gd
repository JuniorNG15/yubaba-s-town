extends SceneTree

const SCENE := preload("res://scenes/world/yubaba_valley.tscn")
const URBANISME := preload("res://scenes/world/yubaba_urbanisme.tscn")
const ARCHITECTURE := preload("res://scenes/world/yubaba_architecture.tscn")
const ARCHITECTURE_R := preload("res://scenes/world/yubaba_architecture_r.tscn")
const PLAN := preload("res://godot/world/plan_vallee.gd")
const VUES := [
	["vue_aerienne", Vector3(-6,9,-28), -.19,.87,151.0],
	["quartier_haut", Vector3(-38,10,-14), .56,.43,27.0],
	["quartier_bas", Vector3(-17,5,-3), -.55,.36,22.0],
	["place_centrale", Vector3(-15,5,3), .43,.34,17.0],
	["foret", Vector3(-53,9,-45), .43,.24,23.0],
	["riviere", Vector3(7,3,-3), .76,.47,22.0],
	["cascade", Vector3(7,8,-77), .27,.42,24.0],
	["montagnes", Vector3(-39,18,-91), .68,.25,40.0],
	["vue_immersive", Vector3(-18,5,3), .34,.13,12.0],
]

var zone: Node3D
var dossier: String
var sauvegarde_ok := true


func _initialize() -> void:
	call_deferred("executer")


func executer() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 2:
		quit(1)
		return
	dossier = args[0]
	var duree := float(args[1])
	var depart := Time.get_ticks_usec()
	var scene := SCENE
	if "--urbanisme" in args:
		scene = URBANISME
	if "--architecture" in args:
		scene = ARCHITECTURE
	if "--architecture-r" in args:
		scene = ARCHITECTURE_R
	zone = scene.instantiate()
	root.add_child(zone)
	var pret := Time.get_ticks_usec()
	if "--sans-ombres" in args:
		zone.soleil.shadow_enabled = false
	await RenderingServer.frame_post_draw
	print("VALLEE " + JSON.stringify({"mode":zone.mode_zone,"resolution":str(root.size),
		"rendu":RenderingServer.get_current_rendering_method(),"pilote":RenderingServer.get_current_rendering_driver_name(),
		"chargement_ms":(Time.get_ticks_usec()-depart)/1000.0,"profil":zone.profil}))
	if "--audit" in args:
		auditer(pret-depart)
	if dossier != "-":
		await captures()
	if duree > 0:
		await create_timer(1.0).timeout
		var indices := [10] if "--continu" in args else [0,8,4,6,1,3,9,10]
		for i in indices:
			await mesurer(i,duree)
	if dossier != "-" and FileAccess.file_exists("res://docs/refonte_3d/previews_03/zone_temoin_vue_aerienne.png"):
		var ancienne := Image.load_from_file("res://docs/refonte_3d/previews_03/zone_temoin_vue_aerienne.png")
		var nouvelle := Image.load_from_file(dossier.path_join("vallee_vue_aerienne.png"))
		ancienne.resize(nouvelle.get_width(),nouvelle.get_height())
		ancienne.convert(nouvelle.get_format())
		var resultat := Image.create_empty(nouvelle.get_width()*2,nouvelle.get_height(),false,nouvelle.get_format())
		resultat.blit_rect(ancienne,Rect2i(Vector2i.ZERO,ancienne.get_size()),Vector2i.ZERO)
		resultat.blit_rect(nouvelle,Rect2i(Vector2i.ZERO,nouvelle.get_size()),Vector2i(nouvelle.get_width(),0))
		sauvegarde_ok = resultat.save_png(dossier.path_join("comparaison_phase_03_04.png")) == OK and sauvegarde_ok
	quit(0 if sauvegarde_ok else 1)


func auditer(construction_usec: int) -> void:
	var total := zone.find_children("*","MeshInstance3D",true,false).size()
	var instances := 0
	var surfaces := 0
	var uniques := {}
	var textures := {}
	for prototype in zone.find_children("Prototype_*","Node3D",true,false):
		for vue in prototype.find_children("*","MeshInstance3D",true,false):
			instances += 1
			for i in range(vue.mesh.get_surface_count()):
				surfaces += 1
				var mat: Material = vue.mesh.surface_get_material(i)
				if mat != null:
					uniques[mat.get_instance_id()] = true
					if mat is StandardMaterial3D and mat.albedo_texture != null:
						textures[mat.albedo_texture.get_instance_id()] = true
	print("AUDIT " + JSON.stringify({"construction_ms":construction_usec*.001,
		"pigment_ms":zone.secteurs.temps_pigment_ms,"maillages_sol_ms":zone.secteurs.temps_maillages_ms,
		"navigation_ms":zone.temps_navigation_ms,"mesh_instances_scene":total,
		"lecture_prototypes_ms":zone.get("temps_lecture_prototypes_ms"),
		"instances_prototypes_ms":zone.get("temps_instances_prototypes_ms"),
		"mesh_instances_prototypes":instances,"surfaces_prototypes":surfaces,
		"materiaux_prototypes":uniques.size(),"textures_prototypes":textures.size(),
		"video_mem_octets_moteur":RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED),
		"ombres":zone.soleil.shadow_enabled}))


func cadrer(i: int) -> void:
	if i == 9:
		zone.controle_camera.choisir(2)
		return
	zone.controle_camera.mode = 3
	var vue: Array = VUES[i]
	zone.controle_camera.cadre(vue[1],vue[2],vue[3],vue[4])


func captures() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dossier))
	await carte(false)
	await carte(true)
	zone.masquer_interface(true)
	for i in range(VUES.size()):
		cadrer(i)
		await create_timer(.6).timeout
		await png(VUES[i][0])
	cadrer(9)
	await create_timer(.8).timeout
	await png("suivi_mara")
	zone.masquer_interface(false)
	cadrer(0)
	await create_timer(.8).timeout
	await png("secteurs_actifs")


func png(nom: String) -> void:
	await RenderingServer.frame_post_draw
	var chemin := dossier.path_join("vallee_"+nom+".png")
	var erreur := root.get_texture().get_image().save_png(chemin)
	sauvegarde_ok = (erreur == OK) and sauvegarde_ok
	print("PNG ", chemin, " ", erreur)


func carte(altitude: bool) -> void:
	var image := Image.create_empty(256,256,false,Image.FORMAT_RGB8)
	var plan = zone.terrain
	for y in range(256):
		for x in range(256):
			var p := Vector2(x-128,y-128)
			var h: float = plan.hauteur(p.x,p.y)
			var couleur := Color("#223c53").lerp(Color("#f3e3bd"),clampf((h+2.0)/40.0,0,1))
			if not altitude:
				couleur = Color("#829756") if plan.biome(p) > .35 else Color("#b2b786")
				if plan.chemin(p) < 2.0:
					couleur = Color("#e1bb87")
			if plan.immerge(p.x,p.y):
				couleur = Color("#3c88b8")
			image.set_pixel(x,y,couleur)
	var couche := CanvasLayer.new()
	couche.layer = 200
	root.add_child(couche)
	var fond := ColorRect.new()
	fond.color = Color("#19282b")
	fond.size = Vector2(root.size)
	couche.add_child(fond)
	var carte_vue := TextureRect.new()
	var cote := minf(root.size.y-72,root.size.x-305)
	carte_vue.texture = ImageTexture.create_from_image(image)
	carte_vue.position = Vector2(24,49)
	carte_vue.size = Vector2.ONE*cote
	carte_vue.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	couche.add_child(carte_vue)
	libelle(couche, "Carte d’altitude" if altitude else "Plan directeur de la vallée",Vector2(24,12),22)
	libelle(couche,"N ↑   ·   256 m × 256 m",Vector2(cote+45,56),18)
	if altitude:
		libelle(couche,"Bleu sombre → crème\n−2 m → 38 m\nEau en bleu",Vector2(cote+45,94),18)
	else:
		for nom in PLAN.LIEUX:
			libelle(couche,"● "+nom,carte_vue.position+(Vector2(PLAN.LIEUX[nom])+Vector2.ONE*128)*cote/256.0,13)
		libelle(couche,"Chemins en ocre\nForêt en vert foncé\nRivière en bleu\nCascade au nord",Vector2(cote+45,94),18)
	await png("carte_altitude" if altitude else "plan_directeur")
	couche.queue_free()


func libelle(parent: Node, texte: String,p: Vector2,taille: int) -> void:
	var label := Label.new()
	label.text = texte
	label.position = p
	label.add_theme_font_size_override("font_size",taille)
	label.add_theme_color_override("font_outline_color",Color("#19282b"))
	label.add_theme_constant_override("outline_size",5)
	parent.add_child(label)


func mesurer(i: int,duree: float) -> void:
	if i != 10:
		cadrer(i)
		await create_timer(.55).timeout
	else:
		zone.controle_camera.mode = 3
	var temps: Array[float] = []
	var appels := 0
	var primitives := 0
	var secteurs_min := 16
	var secteurs_max := 0
	var transition_frame_max := 0.0
	var debut := Time.get_ticks_usec()
	var precedent := debut
	var nom: String = VUES[i][0] if i < VUES.size() else ("suivi_mara" if i == 9 else "traversee")
	zone.secteurs.journal.clear()
	var total_transitions := 0
	while precedent-debut < duree*1000000:
		await process_frame
		var maintenant := Time.get_ticks_usec()
		temps.append((maintenant-precedent)/1000.0)
		precedent = maintenant
		appels = maxi(appels, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME))
		primitives = maxi(primitives, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME))
		secteurs_min = mini(secteurs_min,zone.secteurs.actifs.size())
		secteurs_max = maxi(secteurs_max,zone.secteurs.actifs.size())
		if zone.secteurs.journal.size() > total_transitions:
			total_transitions = zone.secteurs.journal.size()
			transition_frame_max = maxf(transition_frame_max,temps.back())
		if i == 10:
			var t := (maintenant-debut)/1000000.0
			var p := Vector2(88*sin(t*.52),84*cos(t*.52))
			var h: float = zone.terrain.hauteur(p.x,p.y)
			zone.controle_camera.cadre(Vector3(p.x,h+2,p.y),.42,.32,30.0)
	temps.sort()
	var entree := 0
	var pointe := 0.0
	for transition in zone.secteurs.journal:
		if transition.operation != "sortie":
			entree += 1
			pointe = maxf(pointe,transition.ms)
	print("MESURE " + JSON.stringify({"vue":nom,"s":(precedent-debut)/1000000.0,
		"fps":temps.size()*1000000.0/(precedent-debut),
		"p50_ms":temps[ceili(temps.size()*.5)-1],"p95_ms":temps[ceili(temps.size()*.95)-1],
		"p99_ms":temps[ceili(temps.size()*.99)-1],"max_ms":temps.back(),"appels_max":appels,
		"primitives_max":primitives,"secteurs":zone.secteurs.actifs.size(),"entrees":entree,
		"secteurs_min":secteurs_min,"secteurs_max":secteurs_max,"transition_frame_max_ms":transition_frame_max,
		"chargement_secteur_max_ms":pointe,"tour":zone.tour,"sir":zone.compter_sir()}))
