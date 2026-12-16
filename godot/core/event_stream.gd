extends RefCounted

signal evenement_recu(evenement: Dictionary)

var hote := "127.0.0.1"
var port := 8765
var tcp := StreamPeerTCP.new()
var tampon := PackedByteArray()
var connecte := false
var prochain_essai := 0.0
var run_filtre := ""
var run_actif := ""
var ids_recus: Dictionary = {}

func _init() -> void:
	var env := OS.get_environment("PONT_HOTE").strip_edges()
	if not env.is_empty():
		hote = env


func connecter() -> void:
	tcp.disconnect_from_host()
	tcp = StreamPeerTCP.new()
	tampon.clear()
	connecte = false
	prochain_essai = 2.0
	tcp.connect_to_host(hote, port)


func lire(delta: float) -> void:
	tcp.poll()
	var statut := tcp.get_status()
	connecte = statut == StreamPeerTCP.STATUS_CONNECTED
	if connecte:
		var disponibles := tcp.get_available_bytes()
		if disponibles > 0:
			var resultat := tcp.get_data(disponibles)
			if resultat[0] == OK:
				recevoir_octets(resultat[1])
	elif statut != StreamPeerTCP.STATUS_CONNECTING:
		prochain_essai -= delta
		if prochain_essai <= 0.0:
			connecter()


func recevoir_octets(octets: PackedByteArray) -> void:
	tampon.append_array(octets)
	var fin := tampon.rfind(10)
	if fin < 0:
		return
	var complet := tampon.slice(0, fin + 1)
	tampon = tampon.slice(fin + 1)
	for ligne in complet.get_string_from_utf8().split("\n", false):
		ajouter_ligne(ligne)


func ajouter_ligne(ligne: String) -> void:
	var e := decoder(ligne)
	if e.is_empty():
		return
	var run := str(e.get("run_id", ""))
	var id := str(e.get("event_id", ""))
	if (not run_filtre.is_empty() and run != run_filtre
			or not run_actif.is_empty() and run != run_actif
			or not id.is_empty() and ids_recus.has(id)):
		return
	evenement_recu.emit(e)


func confirmer(e: Dictionary) -> void:
	var run := str(e.get("run_id", ""))
	var id := str(e.get("event_id", ""))
	if not run.is_empty():
		run_actif = run
	if not id.is_empty():
		ids_recus[id] = true


func vider() -> void:
	run_actif = ""
	ids_recus.clear()
	tampon.clear()


static func entier_non_negatif(valeur: Variant) -> bool:
	return (valeur is int or valeur is float) and is_finite(float(valeur)) and valeur >= 0 and floor(float(valeur)) == float(valeur) and float(valeur) < 9007199254740992.0


static func decoder(ligne: String) -> Dictionary:
	# Godot peut accepter la fin de fichier avant la fermeture de l'objet.
	if not ligne.strip_edges().ends_with("}"):
		return {}
	var parseur := JSON.new()
	if parseur.parse(ligne) != OK:
		return {}
	var brut: Variant = parseur.data
	if not brut is Dictionary:
		return {}
	if not brut.has("schema_version") and not brut.has("payload"):
		if not brut.get("type") is String or str(brut["type"]).is_empty() or not entier_non_negatif(brut.get("tour")):
			return {}
		return brut
	if brut.get("schema_version") != 1 or not brut.get("payload") is Dictionary:
		return {}
	var champs := ["schema_version", "event_id", "event_type", "run_id", "agent_id", "sequence", "sim_time", "processed_at", "payload"]
	for cle in ["event_id", "event_type", "run_id", "agent_id", "processed_at"]:
		if not brut.get(cle) is String or str(brut[cle]).strip_edges().is_empty():
			return {}
	if not entier_non_negatif(brut.get("sequence")) or not entier_non_negatif(brut.get("sim_time")):
		return {}
	var payload: Dictionary = brut["payload"]
	for cle in payload:
		if cle in champs or (brut.has(cle) and brut[cle] != payload[cle]):
			return {}
	for paire in [["tour", "sim_time"], ["type", "event_type"]]:
		var cle: String = paire[0]
		var valeur: Variant = brut[paire[1]]
		if brut.get(cle, valeur) != valeur or payload.get(cle, valeur) != valeur:
			return {}
	var e: Dictionary = brut.duplicate()
	e.merge(payload, true)
	e["type"] = brut["event_type"]
	e["tour"] = int(brut["sim_time"])
	e["sequence"] = int(brut["sequence"])
	if not e.has("habitant"):
		e["habitant"] = brut["agent_id"]
	return e
