extends RefCounted

const Registre = preload("res://godot/world/location_registry.gd")

signal habitant_modifie(id: String, type_evt: String)
signal lieu_modifie(lieu: String)

const TYPES_AGENT := ["init", "deplacement", "contamination", "guerison", "etat_sanitaire", "decision", "souvenir", "croyance", "confiance", "rag"]
const ETATS_SANITAIRES := {"S": "Sain", "E": "Exposé", "Ia": "Infectieux asymptomatique",
	"Is": "Infectieux symptomatique", "D": "Détecté et isolé", "R": "Guéri"}
const TYPES_PUBLICS := ["mesure", "conversation", "discussion_sociale", "tour_fin", "indicateurs",
	"appel_llm", "routage_laya", "erreur_technique", "injection"]

class Habitant extends RefCounted:
	var id: String
	var nom: String
	var role: String
	var quartier: String
	var lieu: String
	var etat: String
	var etat_sanitaire := ""
	var transition_sanitaire := ""
	var confiance: float
	var croyance_puits: float
	var croyance_contact: float
	var regle := "(aucune décision encore)"
	var detail := ""
	var strategie := ""
	var modele_prevu: Variant
	var derniere_decision: Dictionary = {}
	var souvenirs: Array[String] = []

var habitants: Dictionary = {}
var ids_par_nom: Dictionary = {}
var rag_par_habitant: Dictionary = {}
var conversations: Array[Dictionary] = []
var historique_conversations: Array[Dictionary] = []
const MAX_HISTORIQUE_CONVERSATIONS := 400
var annonce := ""
var lieux := Registre.new()
var indicateurs: Dictionary = {}
var courbes: Array[Dictionary] = []


func resoudre(identite: String) -> String:
	if habitants.has(identite):
		return identite
	return str(ids_par_nom.get(identite, ""))


func appliquer(e: Dictionary, tour: int) -> bool:
	var type_evt := str(e.get("type", ""))
	if type_evt not in TYPES_AGENT and type_evt not in TYPES_PUBLICS:
		return false
	var nom := str(e.get("habitant", ""))
	var id := str(e.get("agent_id", nom))
	var h: Habitant = habitants.get(id)
	if not e.has("agent_id") and h == null:
		id = resoudre(nom)
		h = habitants.get(id)
	if type_evt in TYPES_AGENT and type_evt != "init" and h == null:
		return false
	if type_evt == "init" and h == null:
		id = str(e.get("agent_id", nom))
		h = Habitant.new()
		h.id = id
		h.nom = nom
		h.role = str(e.get("role", ""))
		h.quartier = str(e.get("quartier", ""))
		h.lieu = str(e.get("lieu", "Maison"))
		h.etat = str(e.get("etat", "S"))
		if h.etat not in ["S", "I", "R"]:
			h.etat = "S"
		h.etat_sanitaire = str(e.get("etat_sanitaire", ""))
		h.confiance = float(e.get("confiance", 0.5))
		h.croyance_puits = float(e.get("croyance_puits", 0.0))
		h.croyance_contact = float(e.get("croyance_contact", 0.0))
		h.strategie = str(e.get("strategie_agent", ""))
		h.modele_prevu = e.get("modele_prevu")
		habitants[id] = h
		ids_par_nom[nom] = id
		habitant_modifie.emit(id, type_evt)
	if h != null and (e.has("rag") or e.has("documents")):
		rag_par_habitant[id] = e.get("rag", e.get("documents"))
	match type_evt:
		"deplacement":
			var destination := str(e.get("vers", "Maison"))
			if destination in Registre.DESTINATIONS:
				h.lieu = destination
				habitant_modifie.emit(id, type_evt)
		"contamination", "guerison":
			h.etat = "I" if type_evt == "contamination" else "R"
			habitant_modifie.emit(id, type_evt)
		"etat_sanitaire":
			var etat := str(e.get("etat_sanitaire", ""))
			if not ETATS_SANITAIRES.has(etat):
				return false
			h.transition_sanitaire = "Tour %d · %s → %s" % [
				tour, ETATS_SANITAIRES.get(h.etat_sanitaire, h.etat_sanitaire), ETATS_SANITAIRES[etat]]
			h.etat_sanitaire = etat
			habitant_modifie.emit(id, type_evt)
		"decision":
			h.regle = str(e.get("regle", ""))
			h.detail = str(e.get("detail", ""))
			h.strategie = str(e.get("strategie_agent", h.strategie))
			h.modele_prevu = e.get("modele_prevu", h.modele_prevu)
			h.derniere_decision = e
		"souvenir":
			h.souvenirs.append("Tour %d : %s" % [tour, str(e.get("detail", ""))])
			if h.souvenirs.size() > 3:
				h.souvenirs.pop_front()
		"croyance":
			var valeur := float(e.get("valeur", 0.0))
			if e.get("cible") == "puits":
				h.croyance_puits = valeur
				habitant_modifie.emit(id, type_evt)
			else:
				h.croyance_contact = valeur
		"confiance":
			h.confiance = float(e.get("valeur", h.confiance))
		"mesure":
			var lieu := str(e.get("lieu", ""))
			var action := str(e.get("action", ""))
			lieux.appliquer_mesure(lieu, action)
			annonce = "Conseil, tour %d : %s du lieu %s (%s)" % [tour, action, lieu, str(e.get("motif", ""))]
			lieu_modifie.emit(lieu)
		"rag":
			rag_par_habitant[id] = e.get("rag", e.get("documents", e))
		"conversation":
			var echange := {
				"tour": tour,
				"a": str(e.get("avec", "")), "b": nom,
				"msg": str(e.get("message", "puits")), "ok": bool(e.get("accepte", false)),
				"texte": str(e.get("texte", "")), "reponse": str(e.get("reponse", "")),
				"lieu": str(e.get("lieu", "")),
				"auditeur_id": id, "interlocuteur_id": str(e.get("interlocuteur_id", resoudre(str(e.get("avec", "")))))
			}
			conversations.append(echange)
			historique_conversations.append(echange)
			if historique_conversations.size() > MAX_HISTORIQUE_CONVERSATIONS:
				historique_conversations.pop_front()
		"indicateurs":
			indicateurs = e
			var point := compter_sir()
			point["accord"] = float(e.get("accord", 0.0))
			point["exactitude"] = float(e.get("exactitude", 0.0))
			courbes.append(point)
			if courbes.size() > 300:
				courbes.pop_front()
	return true


func compter_sir() -> Dictionary:
	var comptes := {"S": 0, "I": 0, "R": 0}
	for h in habitants.values():
		comptes[h.etat] += 1
	return comptes


static func normaliser_sir(valeur: Variant) -> Dictionary:
	if not valeur is Dictionary:
		return {}
	var sir := {}
	for etat in ["S", "I", "R"]:
		var nombre: Variant = valeur.get(etat)
		if not (nombre is int or nombre is float) or not is_finite(float(nombre)) or nombre < 0 or floor(float(nombre)) != float(nombre) or float(nombre) >= 9007199254740992.0:
			return {}
		sir[etat] = int(nombre)
	return sir


func vider() -> void:
	habitants.clear()
	ids_par_nom.clear()
	rag_par_habitant.clear()
	conversations.clear()
	historique_conversations.clear()
	lieux.lieux_fermes.clear()
	annonce = ""
	indicateurs = {}
	courbes.clear()
