extends "res://scenes/world/yubaba_urbanisme.gd"

const MAISONS := {
	"H04": ["B",.76,0.0],
	"H05": ["C",.78,-.18],
	"H08": ["A",.89,.06],
}
var temps_lecture_prototypes_ms := 0.0
var temps_instances_prototypes_ms := 0.0
var afficher_prototypes := true


static func importer(lettre: String) -> Node3D:
	var modele: PackedScene = load("res://assets/models/buildings/BLD_Maison_"+lettre+"_05B1.glb")
	return modele.instantiate()


func ressource_prototype(lettre: String) -> PackedScene:
	return load("res://assets/models/buildings/BLD_Maison_"+lettre+"_05B1.glb")


func modele_prototype(lettre: String) -> Node3D:
	var debut := Time.get_ticks_usec()
	var ressource := ressource_prototype(lettre)
	var charge := Time.get_ticks_usec()
	var modele := ressource.instantiate() as Node3D
	temps_lecture_prototypes_ms += (charge-debut)*.001
	temps_instances_prototypes_ms += (Time.get_ticks_usec()-charge)*.001
	return modele


func placer_prototype(parent: Node3D,code: String,p: Vector2,y: float) -> bool:
	if not afficher_prototypes or not MAISONS.has(code) or "--sans-prototypes" in OS.get_cmdline_user_args():
		return false
	var donnees: Array = MAISONS[code]
	var modele := modele_prototype(donnees[0])
	modele.name = "Prototype_"+code
	modele.scale = Vector3(donnees[1],1.0,donnees[1])
	var angle: float = Urbanisme.ORIENTATIONS[code]
	modele.rotation.y = -angle+(PI if code=="H08" else 0.0)
	modele.position = Vector3(p.x,y,p.y+donnees[2])
	for vue in modele.find_children("*","MeshInstance3D",true,false):
		vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(modele)
	return true
