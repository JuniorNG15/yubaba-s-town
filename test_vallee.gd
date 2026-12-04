extends "res://test_zone_temoin.gd"

const VALLEE := preload("res://scenes/world/yubaba_valley.tscn")
var erreurs: Array[String] = []


func verifier(condition: bool, nom: String) -> void:
	if not condition:
		erreurs.append(nom)


func tester() -> void:
	var vallee = instancier_vallee()
	var historique = load("res://scenes/archives/village_historique.tscn").instantiate()
	for scene in [vallee,historique]:
		scene.run_filtre = RUN
		root.add_child(scene)
		scene.set_process(false)
	var plan = vallee.terrain
	var copie: RefCounted = plan.get_script().new()
	copie.graine = plan.graine
	copie.configurer()
	var gauche: Array = plan.carre(Vector2i(-64,-64)).surface_get_arrays(0)
	var droite: Array = plan.carre(Vector2i(0,-64)).surface_get_arrays(0)
	var double: Array = copie.carre(Vector2i(-64,-64)).surface_get_arrays(0)
	for attribut in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL, Mesh.ARRAY_COLOR, Mesh.ARRAY_TEX_UV]:
		verifier(gauche[attribut] == double[attribut],"déterminisme %s" % attribut)
		for z in range(33):
			verifier(gauche[attribut][z*33+32] == droite[attribut][z*33],"joint %s/%s" % [attribut,z])
	verifier(vallee.secteurs.permanents.size()==16,"16 secteurs")
	var pont_x: float = plan.rive(plan.PONT_Z)
	var trajet: PackedVector3Array = vallee.navigation.trajet(Vector3(pont_x-12,3,-3),Vector3(pont_x+11,3,-3))
	verifier(Array(trajet).any(func(p: Vector3) -> bool: return absf(p.x-pont_x)<1.5 and absf(p.z+3)<2.1),"traversée du pont")
	var trajet_long: PackedVector3Array = vallee.navigation.trajet(Vector3(-34,9,-9),Vector3(27,5,-6))
	verifier(trajet_long.size()>20,"liaison intersectorielle")
	for depart in vallee.destinations:
		for arrivee in vallee.destinations:
			if depart == arrivee:
				continue
			var chemin: PackedVector3Array = vallee.navigation.trajet(vallee.point_dans(depart),vallee.point_dans(arrivee))
			verifier(not chemin.is_empty(),"liaison %s → %s" % [depart,arrivee])
			verifier(not Array(chemin).any(func(p: Vector3) -> bool: return plan.immerge(p.x,p.z)),"route hors d’eau %s → %s" % [depart,arrivee])
	for ligne in FileAccess.get_file_as_string("res://data/runs/"+RUN+"/events.jsonl").split("\n",false):
		vallee.ajouter_evenement(ligne)
		historique.ajouter_evenement(ligne)
	verifier(vallee.ids_recus.size()==494,"494 événements")
	for t in range(11):
		vallee.appliquer_tour(t)
		historique.appliquer_tour(t)
		verifier(projection(vallee)==projection(historique),"projection tour %s" % t)
		verifier(vallee.get_node("Marché/MarqueFermeture").visible==vallee.lieux_fermes.has("Marché"),"fermeture tour %s" % t)
	verifier(vallee.tour==10 and vallee.habitants.size()==7 and vallee.tableau.courbes.points.size()==11,"tour 10, agents et courbes")
	verifier(vallee.compter_sir()=={"S":5,"I":0,"R":2},"SIR final")
	var avant := projection(vallee)
	var actifs: Array = vallee.secteurs.actifs.keys()
	var mara: Node3D = vallee.visuels[vallee.ID_MARA].personnage
	for i in range(16):
		vallee.secteurs.actualiser(Vector3(110,8,-110))
	verifier(vallee.secteurs.actifs.keys()!=actifs and vallee.secteurs.actifs.size()<16,"chargement et déchargement")
	verifier(vallee.secteurs.journal.any(func(e: Dictionary) -> bool: return e.operation=="sortie"),"journal de sortie")
	verifier(vallee.visuels[vallee.ID_MARA].personnage==mara and projection(vallee)==avant,"persistance agents et lieux")
	verifier(vallee.navigation.trajet(Vector3(-34,9,-9),Vector3(27,5,-6))==trajet_long,"navigation stable après déchargement")
	vallee.basculer_pause()
	var p := mara.position
	vallee._process(.13)
	verifier(mara.position==p,"pause de la représentation")
	vallee.redemarrer()
	for t in range(11):
		vallee.appliquer_tour(t)
	verifier(projection(vallee)==avant,"rejeu intégral")
	vallee.changer_run("autre")
	verifier(vallee.habitants.is_empty() and vallee.visuels.is_empty() and vallee.routes.is_empty(),"nouveau run")
	verifier(vallee.get_node("Maison").is_inside_tree(),"ancre persistante")
	verifier_plan(plan)
	print("TEST_VALLEE ", "OK" if erreurs.is_empty() else str(erreurs))
	quit(0 if erreurs.is_empty() else 1)


func instancier_vallee() -> Node3D:
	return VALLEE.instantiate()


func verifier_plan(_plan: RefCounted) -> void:
	pass
