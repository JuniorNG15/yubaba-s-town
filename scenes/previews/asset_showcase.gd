extends Node3D

const CATALOGUE := {
	"BLD_House_01": "buildings", "BLD_Market_01": "buildings",
	"CHR_Mara_01": "characters", "PROP_Lantern_01": "props",
	"PROP_Fence_01": "props", "PROP_Crate_01": "props",
	"NAT_Tree_01": "nature", "NAT_Rock_01": "nature",
	"BLD_House_02": "buildings", "BLD_Market_02": "buildings", "CHR_Mara_02": "characters"
}

const COMPARAISON := ["BLD_House_02", "CHR_Mara_02", "BLD_Market_02"]
var camera := Camera3D.new()
var plateau := Node3D.new()
var clips := OptionButton.new()
var stats := Label.new()
var etat := Label.new()
var lecteurs: Array[AnimationPlayer] = []
var cible := Vector3(0, 1.2, 0)
var azimut := 0.65
var elevation := 0.32
var distance := 9.0
var rafraichissement := 0.0


func _ready() -> void:
	add_child(plateau)
	add_child(camera)
	camera.current = true
	camera.fov = 42
	var sol := MeshInstance3D.new()
	var plan := PlaneMesh.new()
	plan.size = Vector2(180, 180)
	sol.mesh = plan
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("#b4aba0")
	mat.roughness = 1.0
	sol.material_override = mat
	add_child(sol)
	var soleil := DirectionalLight3D.new()
	soleil.rotation_degrees = Vector3(-47, -36, 0)
	soleil.light_color = Color("#fff5e9")
	soleil.light_energy = 0.82
	soleil.shadow_enabled = true
	soleil.shadow_blur = 1.6
	add_child(soleil)
	var monde := WorldEnvironment.new()
	monde.environment = Environment.new()
	monde.environment.background_mode = Environment.BG_COLOR
	monde.environment.background_color = Color("#c7c1b9")
	monde.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	monde.environment.ambient_light_color = Color("#e4ebf1")
	monde.environment.ambient_light_energy = 0.72
	add_child(monde)
	var ui := CanvasLayer.new()
	add_child(ui)
	var panneau := PanelContainer.new()
	panneau.position = Vector2(14, 14)
	ui.add_child(panneau)
	var contenu := VBoxContainer.new()
	panneau.add_child(contenu)
	var choix := OptionButton.new()
	contenu.add_child(choix)
	choix.add_item("Échelle · maison, marché et Mara")
	for id in CATALOGUE:
		choix.add_item(id)
	choix.item_selected.connect(afficher)
	contenu.add_child(clips)
	clips.item_selected.connect(jouer)
	contenu.add_child(etat)
	contenu.add_child(stats)
	var aide := Label.new()
	aide.text = "Clic droit + glisser · tourner | Molette · zoom"
	contenu.add_child(aide)
	afficher(0)


func afficher(index: int) -> void:
	for enfant in plateau.get_children():
		plateau.remove_child(enfant)
		enfant.queue_free()
	lecteurs.clear()
	var ids: Array = COMPARAISON if index == 0 else [CATALOGUE.keys()[index - 1]]
	var absents := PackedStringArray()
	for i in range(ids.size()):
		var id: String = ids[i]
		var chemin := "res://assets/models/%s/%s.glb" % [CATALOGUE[id], id]
		if not ResourceLoader.exists(chemin, "PackedScene"):
			absents.append(id)
			continue
		if CATALOGUE[id] == "buildings":
			var enveloppe := "res://scenes/buildings/%s.tscn" % id
			if ResourceLoader.exists(enveloppe, "PackedScene"):
				chemin = enveloppe
		var modele := (load(chemin) as PackedScene).instantiate() as Node3D
		plateau.add_child(modele)
		modele.position.x = (i - 1) * 6.5 if index == 0 else 0.0
		for lecteur in modele.find_children("*", "AnimationPlayer", true, false):
			lecteurs.append(lecteur)
	etat.text = "GLB à importer\n" + "\n".join(absents) if not absents.is_empty() else ""
	clips.clear()
	clips.add_item("Animations")
	for lecteur in lecteurs:
		for clip in lecteur.get_animation_list():
			clips.add_item(clip)
			clips.set_item_metadata(clips.item_count - 1, [lecteur, clip])
	clips.visible = clips.item_count > 1
	distance = 19.0 if index == 0 else 8.5
	cible.y = 1.05 if index > 0 and str(ids[0]).begins_with("CHR_") else 1.45
	if index > 0 and str(ids[0]).begins_with("CHR_"):
		distance = 4.1
	cadrer()


func jouer(index: int) -> void:
	for lecteur in lecteurs:
		lecteur.stop()
	if index > 0:
		var source: Array = clips.get_item_metadata(index)
		source[0].play(source[1])


func cadrer() -> void:
	camera.position = cible + distance * Vector3(sin(azimut) * cos(elevation), sin(elevation), cos(azimut) * cos(elevation))
	camera.look_at(cible)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		azimut -= event.relative.x * 0.008
		elevation = clampf(elevation + event.relative.y * 0.008, -0.05, 1.35)
		cadrer()
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP or event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			distance = clampf(distance * (0.85 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.18), 1.5, 38.0)
			cadrer()


func _process(delta: float) -> void:
	rafraichissement += delta
	if rafraichissement >= 0.25:
		rafraichissement = 0.0
		stats.text = "%s · %d i/s · %d appels" % [
			RenderingServer.get_current_rendering_method(), Engine.get_frames_per_second(),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)]
