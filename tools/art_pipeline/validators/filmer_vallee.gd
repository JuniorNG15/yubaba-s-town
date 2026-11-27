extends SceneTree

const VALLEE := preload("res://scenes/world/yubaba_valley.tscn")
const URBANISME := preload("res://scenes/world/yubaba_urbanisme.tscn")
const DUREE := 36.0
const ROUTE := [
	Vector2(-54,-22),Vector2(-36,-13),Vector2(-16,4),Vector2(9,-3),
	Vector2(37,-13),Vector2(35,-48),Vector2(13,-62),Vector2(6,-75),
]

var zone: Node3D


func _initialize() -> void:
	call_deferred("executer")


func executer() -> void:
	zone = (URBANISME if "--urbanisme" in OS.get_cmdline_user_args() else VALLEE).instantiate()
	root.add_child(zone)
	zone.masquer_interface(true)
	zone.aide_vallee.reparent(zone.interface)
	zone.aide_vallee.position = Vector2(16,18)
	zone.interface.visible = true
	for enfant in zone.interface.get_children():
		if enfant != zone.aide_vallee and enfant is CanvasItem:
			enfant.visible = false
	var temps := 0.0
	while temps < DUREE:
		await process_frame
		temps += root.get_process_delta_time()
		if temps < 5.0:
			zone.controle_camera.cadre(Vector3(-7,9,-26),-.36+temps*.03,.79,140.0)
		elif temps < 28.0:
			var u := (temps-5.0)/23.0*(ROUTE.size()-1)
			var i := floori(u)
			var p: Vector2 = ROUTE[i].lerp(ROUTE[i+1],u-i)
			var h: float = zone.terrain.hauteur(p.x,p.y)
			zone.controle_camera.cadre(Vector3(p.x,h+2.0,p.y),.36,.33,19.0)
		elif zone.controle_camera.mode != 2:
			zone.controle_camera.choisir(2)
	quit()
