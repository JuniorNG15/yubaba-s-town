extends "res://test_vallee.gd"

const SCENE_URBAINE := preload("res://scenes/world/yubaba_urbanisme.tscn")
const PLAN_URBAIN := preload("res://godot/world/plan_urbanisme.gd")


func instancier_vallee() -> Node3D:
	return SCENE_URBAINE.instantiate()


func verifier_plan(plan: RefCounted) -> void:
	var pente_max := 0.0
	for code in PLAN_URBAIN.PARCELLES:
		var parcelle: Array = PLAN_URBAIN.PARCELLES[code]
		var centre: Vector2 = parcelle[0]
		var demi: Vector2 = parcelle[1]
		var entree: Vector2 = parcelle[3]
		var hauteur: float = parcelle[2]
		for signe in [Vector2.ONE,Vector2(-1,1),Vector2(1,-1),-Vector2.ONE]:
			var p: Vector2 = centre+(demi*signe).rotated(PLAN_URBAIN.ORIENTATIONS.get(code,0.0))
			verifier(absf(plan.hauteur(p.x,p.y)-hauteur)<.25,"fondation "+code)
			verifier(not plan.immerge(p.x,p.y),"parcelle sèche "+code)
		verifier(absf(plan.hauteur(entree.x,entree.y)-hauteur)<.55,"seuil "+code)
		verifier(plan.chemin(entree)<3.5,"raccord piéton "+code)
	for ligne in PLAN_URBAIN.ROUTES:
		for i in range(ligne.size()-1):
			var a: Vector3 = ligne[i]
			var b: Vector3 = ligne[i+1]
			var recul := Vector2(b.x-a.x,b.z-a.z).length()
			var pente := absf(b.y-a.y)/recul
			pente_max = maxf(pente_max,pente)
			verifier(pente <= .29,"pente du profil principal")
	print("URBANISME parcelles=", PLAN_URBAIN.PARCELLES.size(), " pente_max_profil_pct=", pente_max*100)
