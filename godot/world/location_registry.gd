extends RefCounted

const DESTINATIONS := ["Maison", "Marché", "École", "Atelier", "Dispensaire", "Puits"]

var lieux_fermes: Dictionary = {}


func appliquer_mesure(lieu: String, action: String) -> void:
	if lieu not in DESTINATIONS:
		return
	if action == "fermeture":
		lieux_fermes[lieu] = true
	elif action == "reouverture":
		lieux_fermes.erase(lieu)
