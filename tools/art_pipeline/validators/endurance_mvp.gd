extends SceneTree

const MVP := preload("res://scenes/world/yubaba_mvp.tscn")
const DUREE := 900.0
const FICHES := ["Confiance","Croyance","Décision","Souvenirs"]
var village: Node3D
var controles := 0
var vues := 0
var agent_ids := {}


func _initialize() -> void:
	call_deferred("executer")


func executer() -> void:
	village = MVP.instantiate()
	root.add_child(village)
	await RenderingServer.frame_post_draw
	var debut := Time.get_ticks_usec()
	var debut_cycle := debut
	var cycle := 0
	var prochain := 0
	var bilan := 0
	var images := 0
	var precedente := Time.get_ticks_usec()
	var max_image := 0.0
	var longueurs: Array[float] = []
	if not verifier(root.size==Vector2i(960,600) and village.profil==0 and village.mode_zone=="Rejeu","configuration"):
		return
	while true:
		await process_frame
		var m := Time.get_ticks_usec()
		var delta_image := (m-precedente)*.001
		max_image = maxf(max_image,delta_image)
		longueurs.append(delta_image)
		precedente = m
		images += 1
		var t := (m-debut_cycle)*.000001
		if prochain==0 and village.habitants.size()==7:
			village.bouton_pause.pressed.emit()
			if not verifier(village.en_pause,"pause"):
				return
			bilan = village.tour
			prochain = 1
		if prochain==1 and t>=2.5:
			if not verifier(village.tour==bilan,"pause fige le tour"):
				return
			village.bouton_pause.pressed.emit()
			if not verifier(not village.en_pause,"reprise"):
				return
			var vitesse := village.bouton_pause.get_parent().get_child(2) as OptionButton
			var index := [1,2,0][cycle%3] as int
			vitesse.select(index)
			vitesse.item_selected.emit(index)
			if not verifier(is_equal_approx(village.lecture.vitesse_lecture,[.5,1.0,2.0][index]),"vitesse"):
				return
			prochain = 2
		if prochain>=2 and prochain<9 and t>=float(prochain)+1.2:
			var ordre := prochain-1
			var choix: OptionButton = village.choix_habitant
			choix.select(ordre)
			choix.item_selected.emit(ordre)
			var id: String = village.selection
			var fiche: String = village.label_details.text
			if not verifier(village.habitants.has(id) and village.panneau_details.visible and FICHES.all(func(cle: String) -> bool: return cle in fiche),"sélection et fiche"):
				return
			agent_ids[id] = true
			var clavier := InputEventKey.new()
			clavier.keycode = [KEY_F1,KEY_F2,KEY_F3,KEY_F4][ordre%4]
			clavier.pressed = true
			village._unhandled_input(clavier)
			vues += 1
			if clavier.keycode==KEY_F3:
				if not verifier(village.cible_suivie()==village.visuels[id].personnage and village.controle_camera.mode==2,"suivi sélectionné"):
					return
			prochain += 1
		if t>40 and not village.lecture.fin_presentee:
			verifier(false,"délai du rejeu")
			return
		if prochain==9 and village.lecture.fin_presentee:
			if not verifier(village.tour==10 and village.habitants.size()==7 and village.ids_recus.size()==494 and village.tableau.courbes.points.size()==11 and village.compter_sir()=={"S":5,"I":0,"R":2} and not village.flux.connecte,"bilan, courbes et mode hors ligne"):
				return
			if not verifier(village.tableau.delais.text=="Délais réseau non mesurés en lecture locale","délais réseau absents du rejeu"):
				return
			print("CYCLE ",JSON.stringify({"n":cycle+1,"s":(m-debut)*.000001,"noeuds":root.get_tree().get_node_count(),
				"objets":Performance.get_monitor(Performance.OBJECT_COUNT),"ressources":Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT)}))
			cycle += 1
			if (m-debut)*.000001>=DUREE:
				break
			var rejeu := village.bouton_pause.get_parent().get_child(1) as Button
			rejeu.pressed.emit()
			debut_cycle = m
			prochain = 0
	longueurs.sort()
	print("ENDURANCE_OK ",JSON.stringify({"s":(Time.get_ticks_usec()-debut)*.000001,"cycles":cycle,
		"controles":controles,"agents":agent_ids.size(),"vues":vues,"images":images,
		"p95_ms":longueurs[ceili(longueurs.size()*.95)-1],"max_image_ms":max_image}))
	quit()


func verifier(condition: bool,nom: String) -> bool:
	controles += 1
	if not condition:
		push_error("ENDURANCE_ECHEC "+nom)
		quit(1)
	return condition
