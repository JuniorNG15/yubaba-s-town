extends RefCounted

const MODES := ["Aérienne", "Immersive", "Suivi de Mara", "Inspection"]
var mode := 0
var cible := Vector3(-3,0,2)
var azimut := -0.18
var elevation := 0.96
var distance := 63.0
var camera: Camera3D
var terrain: RefCounted
var limite_vue := 65.0
var limite_cible := 29.0
var recul_max := 76.0
var accueil := Vector3(-3,0,2)
var recul_aerien := 63.0
var accueil_immersif := Vector3(-9,1.25,0)
var hauteur_cible_sol := 0.0


func choisir(index: int) -> void:
	mode = index
	match index:
		0:
			cible = accueil
			azimut = -0.18
			elevation = 0.96
			distance = recul_aerien
		1:
			cible = accueil_immersif
			azimut = 0.30
			elevation = 0.11
			distance = 10
		2:
			elevation = 0.35
			distance = 8
		3:
			elevation = 0.39
			distance = 13


func cadre(point: Vector3, angle: float, pente: float, recul: float) -> void:
	cible = point
	azimut = angle
	elevation = pente
	distance = recul
	actualiser(1.0)


func actualiser(delta: float, cible_suivi: Node3D = null) -> void:
	if mode == 2 and is_instance_valid(cible_suivi):
		cible = cible_suivi.global_position + Vector3.UP * 1.15
	var vue := cible + distance*Vector3(sin(azimut)*cos(elevation),sin(elevation),cos(azimut)*cos(elevation))
	vue.x = clampf(vue.x,-limite_vue,limite_vue)
	vue.z = clampf(vue.z,-limite_vue,limite_vue)
	vue.y = maxf(vue.y, terrain.hauteur_marche(vue.x,vue.z)+1.1)
	var facteur := 1.0-exp(-10.0*delta)
	camera.position = camera.position.lerp(vue, facteur)
	camera.position.y = maxf(camera.position.y, terrain.hauteur_marche(camera.position.x,camera.position.z)+1.1)
	camera.look_at(cible)


func deplacer(delta: float) -> void:
	if mode == 2:
		return
	var gauche := Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_Q) or Input.is_key_pressed(KEY_LEFT)
	var droite := Input.is_physical_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT)
	var avant := Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_Z) or Input.is_key_pressed(KEY_UP)
	var arriere := Input.is_physical_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN)
	var direction := Vector3(int(droite)-int(gauche),0,int(arriere)-int(avant))
	if direction != Vector3.ZERO:
		cible += direction.normalized().rotated(Vector3.UP,azimut)*delta*10
		cible.x = clampf(cible.x,-limite_cible,limite_cible)
		cible.z = clampf(cible.z,-limite_cible,limite_cible)
		if hauteur_cible_sol > 0.0 and mode != 0:
			cible.y = terrain.hauteur_marche(cible.x,cible.z)+hauteur_cible_sol


func traiter(event: InputEvent) -> bool:
	if event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		azimut -= event.relative.x*.008
		elevation = clampf(elevation + event.relative.y*.008,.08,1.43)
		return true
	if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
		distance = clampf(distance * (.87 if event.button_index==MOUSE_BUTTON_WHEEL_UP else 1.15),3.2,recul_max)
		return true
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_HOME:
			choisir(0)
			return true
		if event.keycode in [KEY_F1,KEY_F2,KEY_F3,KEY_F4]:
			choisir(event.keycode-KEY_F1)
			return true
	return false
