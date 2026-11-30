extends SceneTree

const MVP := preload("res://scenes/world/yubaba_mvp.tscn")
const SORTIE := "res://docs/mvp/soutenance/"
const NOM_AGENT := "corvale-003"
const ETAPES := [0.0,19.0,37.0,55.0,79.0,104.0,124.0]
const TEXTES := [
	"Rejeu local · Survol du village",
	"Rejeu local · Place centrale et marché",
	"Les sept habitants · Plan de présentation",
	"Rejeu local · Déplacements à hauteur d’habitant",
	"Rejeu local · Suivi d’Ilse, croyances et décision",
	"Rejeu local · Courbes et vitesse de lecture",
	"Rejeu local · Bilan au tour 10  |  S = 5 · I = 0 · R = 2",
]
var village: Node3D
var legende: Label


func _initialize() -> void:
	call_deferred("executer")


func executer() -> void:
	village = MVP.instantiate()
	root.add_child(village)
	village.appliquer_tour(0)
	village.basculer_pause()
	if "--captures-seules" in OS.get_cmdline_user_args():
		var ok := true
		for i in [0,1,2,3,4,6]:
			changer_plan(i)
			await process_frame
			await RenderingServer.frame_post_draw
			var nom: String = ["aerienne","place","habitants","immersive","fiche","courbes","tableau_bord"][i]
			var image := root.get_texture().get_image()
			ok = image.save_png(SORTIE+nom+".png")==OK and ok
		print("CAPTURES_SOUTENANCE ",ok)
		quit(0 if ok else 1)
		return
	installer_legende()
	var enregistrement := "--images-video" in OS.get_cmdline_user_args()
	var dossier := "res://.godot/soutenance-images/"
	var index: FileAccess
	if enregistrement:
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dossier))
		index = FileAccess.open(dossier+"chronologie.txt",FileAccess.WRITE)
		if index == null:
			quit(1)
			return
	var origine := Time.get_ticks_usec()
	var derniere_case := -1
	var temps := 0.0
	var etape := -1
	while temps < 144.0:
		await process_frame
		if enregistrement:
			temps = (Time.get_ticks_usec()-origine)*.000001
		else:
			temps += root.get_process_delta_time()
		if etape+1 < ETAPES.size() and temps>=ETAPES[etape+1]:
			etape += 1
			changer_plan(etape)
			legende.text = TEXTES[etape]
		if etape==0:
			village.controle_camera.azimut = -.18+temps*.013
		if etape==3:
			village.controle_camera.azimut = -.32+(temps-ETAPES[3])*.034
		if enregistrement and floori(temps*8)>derniere_case:
			derniere_case = floori(temps*8)
			await RenderingServer.frame_post_draw
			var image := root.get_texture().get_image()
			if image.save_jpg(dossier+str(derniere_case)+".jpg",.84)!=OK:
				quit(1)
				return
			index.store_line(str(derniere_case))
	if index != null:
		index.close()
	print("FILM_SOUTENANCE ",JSON.stringify({"duree":temps,"tour":village.tour,"sir":village.compter_sir()}))
	quit(0 if village.tour==10 and village.compter_sir()=={"S":5,"I":0,"R":2} else 1)


func aller_au_tour(t: int) -> void:
	for i in range(t+1):
		village.appliquer_tour(i)
	if not village.en_pause:
		village.basculer_pause()


func cadrer(cible: Vector3,angle: float,pente: float,distance: float) -> void:
	village.controle_camera.mode = 3
	village.controle_camera.cadre(cible,angle,pente,distance)


func changer_plan(i: int) -> void:
	village.masquer_interface(i<4)
	match i:
		0:
			cadrer(Vector3(-21,9,-5),-.18,.84,89)
		1:
			aller_au_tour(3)
			cadrer(Vector3(-13,4.55,3),-.50,.26,17.5)
		2:
			village.set_process(false)
			var ids: Array = village.visuels.keys()
			ids.sort()
			for j in range(ids.size()):
				var p := Vector2(-18.9+j*1.47,24.0)
				var acteur: Node3D = village.visuels[ids[j]].personnage
				acteur.position = Vector3(p.x,village.terrain.hauteur(p.x,p.y),p.y)
				for enfant in acteur.get_children():
					if enfant.name in ["MaraV2","ActeurAnime"]:
						enfant.rotation.y = 0
					elif enfant is Label3D:
						enfant.visible = enfant.name!="EtatSIR"
			cadrer(Vector3(-14.49,5.15,24.0),.02,.14,11.3)
		3:
			village.set_process(true)
			village.redemarrer()
			village.appliquer_tour(0)
			village.lecture.vitesse_lecture = .5
			if village.en_pause:
				village.basculer_pause()
			cadrer(Vector3(-15,4.5,3.8),-.36,.17,13.5)
		4:
			aller_au_tour(5)
			village.selection = NOM_AGENT
			village.actualiser_details()
			village.controle_camera.choisir(2)
			village.controle_camera.actualiser(1.0,village.cible_suivie())
		5:
			village.redemarrer()
			village.lecture.vitesse_lecture = 2.0
			if village.en_pause:
				village.basculer_pause()
			cadrer(Vector3(-18,5,-1),-.34,.54,29.0)
		6:
			aller_au_tour(10)
			village.selection = ""
			village.actualiser_details()
			cadrer(Vector3(-13,4.55,3),-.50,.26,17.5)


func installer_legende() -> void:
	var couche := CanvasLayer.new()
	couche.layer = 9
	root.add_child(couche)
	var fond := PanelContainer.new()
	fond.position = Vector2(350,root.size.y-49)
	var style := StyleBoxFlat.new()
	style.bg_color = Color("#172831f2")
	style.set_corner_radius_all(7)
	style.content_margin_left = 12
	style.content_margin_right = 12
	style.content_margin_top = 7
	style.content_margin_bottom = 7
	fond.add_theme_stylebox_override("panel",style)
	couche.add_child(fond)
	legende = Label.new()
	legende.add_theme_font_size_override("font_size",15)
	fond.add_child(legende)
