extends SceneTree

var village = preload("res://node_3d.gd").new()
var echecs := 0

func verifier(condition: bool, message: String) -> void:
	if not condition:
		echecs += 1
		push_error(message)

func envoyer(seq: int, type_evt: String, payload: Dictionary, run_id: String = "demo", date: String = "test") -> void:
	village.ajouter_evenement(JSON.stringify({"schema_version": 1, "event_id": run_id + str(seq),
		"event_type": type_evt, "run_id": run_id, "agent_id": payload.get("habitant", "Alice"), "sequence": seq - 1,
		"sim_time": payload["tour"], "processed_at": date, "payload": payload}))

func _initialize() -> void:
	village.run_filtre = "demo"
	envoyer(1, "init", {"tour": 0, "etat": "I"}, "autre")
	verifier(village.evenements_par_tour.is_empty(), "run etranger")
	envoyer(1, "init", {"tour": 0, "etat": "S"})
	village.appliquer_tour(0)
	verifier(village.habitants.is_empty(), "init attend tour_fin")
	envoyer(3, "tour_fin", {"tour": 0})
	verifier(not village.tour_disponible(0), "attendre trou de sequence")
	envoyer(2, "init", {"tour": 0, "habitant": "Bob", "etat": "I"})
	envoyer(2, "init", {"tour": 0, "habitant": "Bob", "etat": "I"})
	village.appliquer_tour(0)
	verifier(village.habitants.size() == 2, "deux habitants")
	verifier(village.applications == 3, "deduplication")
	village.appliquer_tour(0)
	verifier(village.applications == 3, "tour applique une seule fois")
	envoyer(5, "tour_fin", {"tour": 1})
	var date := Time.get_datetime_string_from_unix_time(int(Time.get_unix_time_from_system()) - 2) + ".125000+00:00"
	envoyer(4, "conversation", {"tour": 1, "habitant": "Alice", "avec": "Bob", "accepte": false,
		"texte": "La fièvre pourrait venir du puits.", "reponse": "Je doute. Mara semblait malade à l’atelier."}, "demo", date)
	var reception: float = village.delais_reception_ms
	var attente: float = village.delais_application_ms
	var appliquees: int = village.applications_mesurees
	verifier(village.receptions_mesurees == 1 and reception >= 1800, "délai avant réception")
	OS.delay_msec(35)
	village.appliquer_tour(1)
	verifier(village.delais_reception_ms == reception and village.delais_application_ms - attente >= 30, "attente mesurée après réception")
	verifier(village.applications_mesurees == appliquees + 2, "deux événements timés au tour")
	verifier(village.conv_tour[0]["a"] == "Bob" and village.conv_tour[0]["b"] == "Alice", "sens emetteur recepteur")
	var dialogue: Dictionary = village.conv_tour[0].duplicate()
	verifier(village.historique_conversations.size() == 1, "historique conversation")
	verifier(str(village.historique_conversations[0]["texte"]).contains("puits"), "texte historique")
	village.redemarrer()
	village.appliquer_tour(0)
	village.appliquer_tour(1)
	verifier(village.historique_conversations.size() == 1, "historique reconstruit au rejeu")
	verifier(village.conv_tour.size() == 1 and village.conv_tour[0] == dialogue, "mêmes répliques au rejeu visuel")
	verifier(village.applications_mesurees == appliquees + 2, "rejeu visuel sans double comptage")
	envoyer(6, "decision", {"tour": 2, "documents": [{"id": "doc1"}], "regle": "RAG"})
	envoyer(7, "tour_fin", {"tour": 2})
	village.appliquer_tour(2)
	verifier(village.rag_par_habitant.has("Alice"), "documents RAG")
	verifier(village.compter_sir() == {"S": 1, "I": 1, "R": 0}, "compteurs SIR")
	village.vider()
	village.run_filtre = ""
	village.ajouter_evenement('{"tour":0,"type":"init","habitant":"Ancien"}')
	village.appliquer_tour(0)
	village.ajouter_evenement('{"tour":0,"type":"init","habitant":"Tardif"}')
	verifier(village.habitants.size() == 2, "anciens init progressifs")
	village.ajouter_evenement("invalide")
	village.redemarrer()
	village.free()
	print("TEST_NODE_3D echecs=%d" % echecs)
	quit(0 if echecs == 0 else 1)
