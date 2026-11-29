extends "res://scenes/previews/zone_temoin.gd"

const PlanVallee := preload("res://godot/world/plan_vallee.gd")
const SecteursVallee := preload("res://godot/world/secteurs_vallee.gd")
const BiomesVallee := preload("res://godot/world/biomes_vallee.gd")
const NavigationVallee := preload("res://godot/world/navigation_vallee.gd")
const Hydrographie := preload("res://godot/world/hydrographie_vallee.gd")
const SILHOUETTES := {
	"Maison": preload("res://assets/models/buildings/BLD_House_01.glb"),
	"Marché": preload("res://assets/models/buildings/BLD_Market_01.glb"),
}

@export_enum("Économie", "Équilibré", "Qualité") var profil := 1
var secteurs := SecteursVallee.new()
var soleil: DirectionalLight3D
var temps_etiquettes := 0.0
var aide_vallee: Label
var compteur_secteurs := 0.0
var temps_navigation_ms := 0.0


func creer_village() -> void:
	terrain = creer_plan()
	terrain.taille = PlanVallee.COTE
	terrain.graine = graine_terrain
	terrain.configurer()
	rng.seed = graine_terrain
	navigation = NavigationVallee.new()
	secteurs.plan = terrain
	secteurs.fabrique = BiomesVallee.new()
	var arguments := OS.get_cmdline_user_args()
	if "--economie" in arguments:
		profil = 0
	elif "--qualite" in arguments:
		profil = 2
	secteurs.statique = "--statique" in arguments
	add_child(secteurs)
	secteurs.installer()
	for i in range(4):
		secteurs.actualiser(Vector3(-16,4,0))
	Hydrographie.new().installer(self,terrain)
	var pont := Node3D.new()
	add_child(pont)
	var x: float = terrain.rive(terrain.PONT_Z)
	pont.scale.x = 1.57
	pont.position = Vector3(x*(1.0-pont.scale.x),3.22,0)
	DecorTemoin.new().pont(pont,terrain)
	var obstacles: Array[Rect2] = []
	for nom in presentation.lieux.DESTINATIONS:
		var p: Vector2 = PlanVallee.LIEUX[nom]
		batiments[nom]["pos"] = Vector3(p.x,terrain.hauteur(p.x,p.y),p.y)
		creer_batiment(nom)
		if SILHOUETTES.has(nom):
			installer_lod(nom)
		var demi := Vector2(2.8,2.15) if BATIMENTS_V2.has(nom) else Vector2(1.15,1.15)
		obstacles.append(Rect2(p-demi,demi*2))
	obstacles.append_array(obstacles_decoratifs())
	var debut_navigation := Time.get_ticks_usec()
	navigation.construire(terrain,obstacles)
	temps_navigation_ms = (Time.get_ticks_usec()-debut_navigation)*.001
	var decor := DecorTemoin.new()
	for p in [Vector2(-18,0),Vector2(-10,6),Vector2(-35,-9),Vector2(18,-5)]:
		decor.placer(self,DecorTemoin.LANTERNE,terrain,p,.55)
	for p in [Vector2(-12,-3),Vector2(-36,-12)]:
		decor.placer(self,DecorTemoin.CAISSE,terrain,p,.34)
	installer_horizon()


func creer_plan() -> RefCounted:
	return PlanVallee.new()


func obstacles_decoratifs() -> Array[Rect2]:
	return []


func installer_lod(nom: String) -> void:
	var lieu := get_node(nom)
	# Les ancres et le signal de fermeture restent attachés au lieu.
	for vue in lieu.find_children("*","MeshInstance3D",true,false):
		vue.visibility_range_end = 57.0
	var modele: Node3D = SILHOUETTES[nom].instantiate()
	lieu.add_child(modele)
	for vue in modele.find_children("*","MeshInstance3D",true,false):
		vue.visibility_range_begin = 57.0
		vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func installer_horizon() -> void:
	var bande := SurfaceTool.new()
	bande.begin(Mesh.PRIMITIVE_TRIANGLES)
	for rang in range(3):
		for cote in range(4):
			var angle := cote*PI*.5
			var debut := 128.0+rang*38.0
			for i in range(128):
				var x := -debut+i*debut/64.0
				var xx := x+debut/64.0
				var fin := debut+38.0
				var a := Vector3(x,0,-debut).rotated(Vector3.UP,angle)
				var b := Vector3(xx,0,-debut).rotated(Vector3.UP,angle)
				var c := Vector3(xx*fin/debut,0,-fin).rotated(Vector3.UP,angle)
				var d := Vector3(x*fin/debut,0,-fin).rotated(Vector3.UP,angle)
				a.y = altitude_horizon(a,rang)
				b.y = altitude_horizon(b,rang)
				c.y = altitude_horizon(c,rang+1)
				d.y = altitude_horizon(d,rang+1)
				for p in [a,b,d,b,c,d]:
					var couleur := Color("#485e50").lerp(Color("#889ba3"),smoothstep(137,242,maxf(absf(p.x),absf(p.z))))
					bande.set_color(couleur.srgb_to_linear())
					bande.add_vertex(p)
	bande.generate_normals()
	var montagnes := MeshInstance3D.new()
	montagnes.name = "Massifs"
	montagnes.mesh = bande.commit()
	montagnes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	montagnes.material_override = mat
	add_child(montagnes)


func altitude_horizon(p: Vector3,rang: int) -> float:
	if rang == 0:
		return terrain.hauteur(p.x,p.z)
	var angle := atan2(p.z,p.x)
	return 15.0+rang*11.0 + 16.0*pow(absf(sin(angle*5.5+.24*rang)),1.7)+7.8*sin(angle*14.0+.63*rang)


func creer_eclairage() -> void:
	var ciel := ProceduralSkyMaterial.new()
	ciel.sky_top_color = Color("#6594bd")
	ciel.sky_horizon_color = Color("#bbd1db")
	ciel.ground_horizon_color = Color("#89999c")
	ciel.ground_bottom_color = Color("#4b6465")
	var environnement := Environment.new()
	environnement.background_mode = Environment.BG_SKY
	environnement.sky = Sky.new()
	environnement.sky.sky_material = ciel
	environnement.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environnement.ambient_light_color = Color("#dce6ef")
	environnement.ambient_light_energy = .36
	environnement.fog_enabled = true
	environnement.fog_light_color = Color("#a6bbc8")
	environnement.fog_density = .0011
	environnement.fog_sky_affect = .23
	var monde := WorldEnvironment.new()
	monde.environment = environnement
	add_child(monde)
	soleil = DirectionalLight3D.new()
	soleil.rotation_degrees = Vector3(-44,-31,0)
	soleil.light_color = Color("#fff3df")
	soleil.light_energy = .76
	add_child(soleil)
	appliquer_profil(profil)


func appliquer_profil(valeur: int) -> void:
	profil = clampi(valeur,0,2)
	soleil.shadow_enabled = profil > 0
	soleil.directional_shadow_max_distance = 31.0 if profil == 1 else 53.0
	soleil.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	soleil.shadow_blur = 1.35


func creer_camera() -> void:
	super.creer_camera()
	controle_camera.limite_vue = 127
	controle_camera.limite_cible = 123
	controle_camera.hauteur_cible_sol = 1.5
	controle_camera.recul_max = 230
	controle_camera.accueil = Vector3(-3,4,-26)
	controle_camera.accueil_immersif = Vector3(-15,5.5,3)
	controle_camera.recul_aerien = 155
	controle_camera.choisir(0)
	controle_camera.actualiser(1.0)
	aide_vallee = Label.new()
	statut_zone.get_parent().add_child(aide_vallee)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_F6:
		appliquer_profil((profil+1)%3)
		return
	super._unhandled_input(event)


func _process(delta: float) -> void:
	super._process(delta)
	compteur_secteurs += delta
	if compteur_secteurs >= .06:
		compteur_secteurs = 0
		secteurs.actualiser(controle_camera.cible)
	temps_etiquettes += delta
	if temps_etiquettes < .22:
		return
	temps_etiquettes = 0
	aide_vallee.text = "%s · %d/%d secteurs · dernier chargement %.1f ms · F6 profil" % [
		["Économie","Équilibré","Qualité"][profil],secteurs.actifs.size(),secteurs.permanents.size(),secteurs.dernier_chargement_ms]
	var places: Array[Vector2] = []
	var ordre := visuels.keys()
	if ordre.has(selection):
		ordre.erase(selection)
		ordre.push_front(selection)
	for identifiant in ordre:
		var agent: Node3D = visuels[identifiant].personnage
		var p := agent.global_position + Vector3.UP*2.2
		var position_ecran := camera.unproject_position(p)
		var prioritaire: bool = identifiant == selection or (identifiant == ID_MARA and controle_camera.mode==2)
		var visible_nom := not camera.is_position_behind(p) and (prioritaire or (camera.position.distance_to(p)<19 and not places.any(func(a: Vector2) -> bool: return a.distance_to(position_ecran)<52)))
		if visible_nom:
			places.append(position_ecran)
		for enfant in agent.get_children():
			if enfant is Label3D:
				enfant.visible = visible_nom
