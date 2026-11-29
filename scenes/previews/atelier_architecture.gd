extends Node3D

const ARCHITECTURE := preload("res://scenes/world/yubaba_architecture.gd")

var camera := Camera3D.new()
var environnement := WorldEnvironment.new()
var azimut := .06
@export var raffine := false


func _ready() -> void:
	var sol := MeshInstance3D.new()
	var plan := PlaneMesh.new()
	plan.size = Vector2(200,200)
	sol.mesh = plan
	var pigment := StandardMaterial3D.new()
	pigment.albedo_color = Color("#9e9580")
	pigment.roughness = 1.0
	sol.material_override = pigment
	add_child(sol)
	for i in range(3):
		var maison := importer(["A","B","C"][i])
		maison.position.x = (i-1)*6.7
		add_child(maison)
	var lumiere := DirectionalLight3D.new()
	lumiere.rotation_degrees = Vector3(-38,-30,0)
	lumiere.light_color = Color("#fff1da")
	lumiere.light_energy = .82
	lumiere.shadow_enabled = true
	lumiere.directional_shadow_max_distance = 38
	add_child(lumiere)
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color("#a9bcbe")
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color("#edf3f1")
	e.ambient_light_energy = .46
	environnement.environment = e
	add_child(environnement)
	add_child(camera)
	camera.current = true
	camera.fov = 42
	cadrer(Vector3(0,1.8,0),Vector3(0,6.0,23.1))


func importer(lettre: String) -> Node3D:
	if not raffine:
		return ARCHITECTURE.importer(lettre)
	var architecture_r = load("res://scenes/world/yubaba_architecture_r.gd")
	var modele: Node3D = architecture_r.charger(lettre).instantiate()
	architecture_r.harmoniser_materiau(modele)
	return modele


func cadrer(cible: Vector3,position_camera: Vector3) -> void:
	camera.position = position_camera
	camera.look_at(cible)


func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode in [KEY_LEFT,KEY_RIGHT]:
		azimut += -.23 if event.keycode==KEY_LEFT else .23
		cadrer(Vector3(0,1.9,0),Vector3(23.1*sin(azimut),6.0,23.1*cos(azimut)))
