extends "res://tools/art_pipeline/validators/observer_vallee.gd"

const PLAN_URBAIN := preload("res://godot/world/plan_urbanisme.gd")
const CADRES := [
	["aerienne",Vector3(-23,10,-4),.23,.89,78.0],
	["quartier_haut",Vector3(-42,10,-15),.34,.37,30.0],
	["quartier_bas",Vector3(-16,5,9),.42,.37,25.0],
	["place_centrale",Vector3(-14,5,3),-.60,.30,16.0],
	["secteur_artisanal",Vector3(28,5,-8),.41,.34,25.0],
	["terrasses_soutenements",Vector3(-34,7,-9),.63,.26,20.0],
	["pont_berges",Vector3(8,3,-3),.76,.40,23.0],
	["cascade",Vector3(7,8,-77),.30,.35,26.0],
]


func executer() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		quit(1)
		return
	dossier = args[0]
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dossier))
	zone = URBANISME.instantiate()
	root.add_child(zone)
	zone.masquer_interface(true)
	await carte_urbaine(0)
	await carte_urbaine(1)
	await carte_urbaine(2)
	for v in CADRES:
		await cadrage(zone,v)
		await png(v[0])
	var apres := Image.load_from_file(dossier.path_join("vallee_quartier_haut.png"))
	root.remove_child(zone)
	zone.queue_free()
	zone = SCENE.instantiate()
	root.add_child(zone)
	zone.masquer_interface(true)
	await cadrage(zone,CADRES[1])
	await RenderingServer.frame_post_draw
	var avant := root.get_texture().get_image()
	var taille := avant.get_size()
	var montage := Image.create_empty(taille.x*2,taille.y,false,avant.get_format())
	apres.convert(avant.get_format())
	montage.blit_rect(avant,Rect2i(Vector2i.ZERO,taille),Vector2i.ZERO)
	montage.blit_rect(apres,Rect2i(Vector2i.ZERO,taille),Vector2i(taille.x,0))
	sauvegarde_ok = montage.save_png(dossier.path_join("comparaison_04_05a.png")) == OK and sauvegarde_ok
	quit(0 if sauvegarde_ok else 1)


func cadrage(scene: Node3D,v: Array) -> void:
	scene.controle_camera.mode = 3
	scene.controle_camera.cadre(v[1],v[2],v[3],v[4])
	await create_timer(.65).timeout


func carte_urbaine(mode: int) -> void:
	const TAILLE := 384
	var origine := Vector2(-76,-92) if mode==0 else Vector2(-61,-34)
	var etendue := 111.0 if mode==0 else 103.0
	var carte := Image.create_empty(TAILLE,TAILLE,false,Image.FORMAT_RGB8)
	var plan = zone.terrain
	for j in range(TAILLE):
		for i in range(TAILLE):
			var p := origine+Vector2(i,j)*etendue/TAILLE
			var h: float = plan.hauteur(p.x,p.y)
			var couleur: Color = plan.teinte(p,h)
			if mode == 2:
				var pente := Vector2(plan.hauteur(p.x+1,p.y)-plan.hauteur(p.x-1,p.y),
					plan.hauteur(p.x,p.y+1)-plan.hauteur(p.x,p.y-1)).length()*.5
				couleur = Color("#78a488") if pente < .12 else (Color("#dac587") if pente < .25 else Color("#ab6551"))
			if plan.immerge(p.x,p.y):
				couleur = Color("#3c83a6")
			carte.set_pixel(i,j,couleur)
	var couche := CanvasLayer.new()
	couche.layer = 200
	root.add_child(couche)
	var fond := ColorRect.new()
	fond.color = Color("#233335")
	fond.size = Vector2(root.size)
	couche.add_child(fond)
	var vue := TextureRect.new()
	vue.texture = ImageTexture.create_from_image(carte)
	vue.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	vue.position = Vector2(22,54)
	var cote := minf(root.size.y-74,root.size.x-272)
	vue.size = Vector2.ONE*cote
	couche.add_child(vue)
	var titres := ["Plan directeur","Plan des parcelles","Carte des pentes"]
	libelle(couche,titres[mode],Vector2(22,13),24)
	var legende := ["N ↑ · Emprise 111 m\n1. Quartier haut\n2. Place et marché\n3. Pont du village\n4. Atelier\n5. Cascade amont",
		"N ↑ · Emprise 103 m\nH · Habitation\nM · Marché\nECO · École\nDSP · Dispensaire\nATL · Atelier\nPUI · Puits",
		"N ↑ · Pente locale\nVert < 12 %\nOcre 12–25 %\nBrun > 25 %\nEau en bleu"]
	libelle(couche,legende[mode],Vector2(cote+47,62),19)
	libelle(couche,"Origine du cadrage\nX %d m · Z %d m" % [origine.x,origine.y],Vector2(cote+47,288),16)
	var barre := ColorRect.new()
	barre.position = Vector2(cote+48,365)
	barre.size = Vector2(20.0/etendue*cote,3)
	barre.color = Color("#e4cc94")
	couche.add_child(barre)
	libelle(couche,"20 m",barre.position+Vector2(0,7),14)
	if mode == 0:
		var points := [Vector2(-43,-19),Vector2(-14,3),Vector2(9,-3),Vector2(27,-10),Vector2(7,-77)]
		for i in range(points.size()):
			libelle(couche,str(i+1),vue.position+(points[i]-origine)*cote/etendue,20)
	if mode == 1:
		for jardin in PLAN_URBAIN.JARDINS:
			var reserve := ColorRect.new()
			reserve.color = Color("#a9c182c0")
			reserve.position = vue.position+(jardin.position-origine)*cote/etendue
			reserve.size = jardin.size*cote/etendue
			couche.add_child(reserve)
			libelle(couche,"Jardin",reserve.position,11)
		for code in PLAN_URBAIN.PARCELLES:
			var parcelle: Array = PLAN_URBAIN.PARCELLES[code]
			var p: Vector2 = parcelle[0]
			var d: Vector2 = parcelle[1]
			var emprise := ColorRect.new()
			emprise.color = Color("#e4cc94a0")
			emprise.position = vue.position+(p-d-origine)*cote/etendue
			emprise.size = d*2.0*cote/etendue
			couche.add_child(emprise)
			libelle(couche,code,emprise.position,12)
	await png(["plan_directeur","plan_parcelles","carte_pentes"][mode])
	couche.queue_free()
