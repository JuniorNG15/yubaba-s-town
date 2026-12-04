extends SceneTree

const RUN := "7a4df63c-5c2e-423e-bbff-e067c2dcaf93"
const JOURNAL := "res://data/runs/" + RUN + "/events.jsonl"

var mesures: Array[float] = []
var precedent := 0
var mesure_active := false


func _initialize() -> void:
	call_deferred("mesurer")


func mesurer() -> void:
	seed(42)
	var debut := Time.get_ticks_usec()
	var village = load("res://scenes/archives/village_historique.tscn").instantiate()
	village.run_filtre = RUN
	root.add_child(village)
	for ligne in FileAccess.get_file_as_string(JOURNAL).split("\n", false):
		village.ajouter_evenement(ligne)
	village.appliquer_tour(0)
	village.basculer_pause()
	await RenderingServer.frame_post_draw
	var chargement := (Time.get_ticks_usec() - debut) / 1000.0
	await create_timer(2.0).timeout
	village.basculer_pause()
	precedent = Time.get_ticks_usec()
	mesure_active = true
	await create_timer(16.5).timeout
	mesure_active = false
	if village.ids_recus.size() != 494 or village.habitants.size() != 7 or village.tour != 10 or village.tableau.courbes.points.size() != 11 or village.compter_sir() != {"S": 5, "I": 0, "R": 2} or mesures.is_empty():
		push_error("Le rejeu de référence a divergé")
		quit(1)
		return
	var total := 0.0
	for ms in mesures:
		total += ms
	mesures.sort()
	print("MESURE " + JSON.stringify({
		"fenetre": str(root.size), "rendu": RenderingServer.get_current_rendering_method(),
		"pilote": RenderingServer.get_current_rendering_driver_name(), "gpu": RenderingServer.get_video_adapter_name(),
		"images": mesures.size(), "fps": mesures.size() * 1000.0 / total,
		"mediane_ms": mesures[ceili(mesures.size() * 0.50) - 1],
		"p95_ms": mesures[ceili(mesures.size() * 0.95) - 1],
		"chargement_ms": chargement
	}))
	var options := OS.get_cmdline_user_args()
	if not options.is_empty():
		await RenderingServer.frame_post_draw
		if root.get_texture().get_image().save_png(options[0]) != OK:
			quit(1)
			return
	quit()


func _process(_delta: float) -> bool:
	if mesure_active:
		var maintenant := Time.get_ticks_usec()
		mesures.append((maintenant - precedent) / 1000.0)
		precedent = maintenant
	return false
