extends RefCounted

const SECONDES_PAR_TOUR := 1.5

var evenements_par_tour: Dictionary = {}
var sequences_en_attente: Dictionary = {}
var prochaine_sequence := 0
var tours_termines: Dictionary = {}
var tours_appliques: Dictionary = {}
var protocole_versionne := false
var fin_run: Dictionary = {}
var fin_presentee := false
var tour_max := 0
var tour := 0
var minuteur := 0.0
var en_pause := false
var vitesse_lecture := 1.0


func enregistrer(e: Dictionary) -> bool:
	var t := int(e["tour"])
	var fin: bool = e["type"] == "run_fin"
	var versionne := e.has("schema_version")
	if tours_appliques.has(t) and not fin:
		return not versionne and not protocole_versionne
	if versionne:
		var seq := int(e["sequence"])
		if seq < prochaine_sequence or sequences_en_attente.has(seq):
			return false
		if not fin_run.is_empty() and seq >= int(fin_run.get("sequence", -1)):
			return false
		if not fin and tours_termines.has(t) and seq > int(tours_termines[t]["sequence"]):
			return false
		protocole_versionne = true
		sequences_en_attente[seq] = true
		while sequences_en_attente.erase(prochaine_sequence):
			prochaine_sequence += 1
	if fin:
		fin_run = e
		return true
	if not evenements_par_tour.has(t):
		evenements_par_tour[t] = []
	evenements_par_tour[t].append(e)
	if e["type"] == "tour_fin":
		tours_termines[t] = e
	tour_max = maxi(tour_max, t)
	return true


func sequence_complete(seq: int) -> bool:
	return seq >= 0 and seq < prochaine_sequence


func disponible(t: int) -> bool:
	if not evenements_par_tour.has(t):
		return false
	if not protocole_versionne:
		return true
	return tours_termines.has(t) and sequence_complete(int(tours_termines[t]["sequence"]))


func prendre(t: int) -> Array:
	if tours_appliques.has(t) or not disponible(t) or (t > 0 and not tours_appliques.has(t - 1)):
		return []
	var evenements: Array = evenements_par_tour[t].duplicate()
	if protocole_versionne:
		evenements.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["sequence"] < b["sequence"])
	tours_appliques[t] = true
	tour = t
	return evenements


func prochain_tour(delta: float, mode_validation: bool) -> int:
	if not tours_appliques.has(0):
		return 0 if disponible(0) else -1
	if en_pause and not mode_validation:
		return -1
	minuteur += delta*vitesse_lecture
	if (mode_validation or minuteur >= SECONDES_PAR_TOUR) and disponible(tour + 1):
		minuteur = 0.0
		return tour + 1
	return -1


func fin_disponible() -> bool:
	return (not fin_run.is_empty() and tours_appliques.has(int(fin_run["tour"]))
		and (not protocole_versionne or sequence_complete(int(fin_run.get("sequence", -1)))))


func rembobiner() -> void:
	tours_appliques.clear()
	fin_presentee = false
	tour = 0
	minuteur = 0.0


func vider() -> void:
	rembobiner()
	evenements_par_tour.clear()
	sequences_en_attente.clear()
	prochaine_sequence = 0
	tours_termines.clear()
	protocole_versionne = false
	fin_run = {}
	tour_max = 0
