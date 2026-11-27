extends SceneTree

const ZONE := preload("res://scenes/previews/zone_temoin.tscn")
var zone: Node3D
var temps := 0.0
var plan := 0


func _initialize() -> void:
	call_deferred("installer")


func installer() -> void:
	zone = ZONE.instantiate()
	root.add_child(zone)
	zone.masquer_interface(true)


func _process(delta: float) -> bool:
	if not is_instance_valid(zone):
		return false
	temps += delta
	var camera = zone.controle_camera
	if temps < 4.2:
		camera.azimut = lerpf(-.38,.22,temps/4.2)
	elif temps < 10.0:
		if plan == 0:
			plan = 1
			camera.choisir(2)
			camera.azimut = .56
			camera.distance = 5.7
	elif temps < 15.2:
		if plan == 1:
			plan = 2
			camera.choisir(3)
			camera.cible = Vector3(7, .2, -3)
			camera.distance = 13
			camera.azimut = .5
	else:
		if plan == 2:
			plan = 3
			camera.choisir(0)
			zone.masquer_interface(false)
		if temps >= 17.25:
			print("FILM zone_tour=",zone.tour," sir=",zone.compter_sir())
			quit()
	return false
