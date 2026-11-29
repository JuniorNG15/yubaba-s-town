extends "res://godot/world/plan_urbanisme.gd"

const TAILLE_CASE := 8.0
var segments := {}


func _init() -> void:
	super._init()
	for axe in axes:
		for i in range(axe.size()-1):
			var a := Vector2(axe[i].x,axe[i].z)
			var b := Vector2(axe[i+1].x,axe[i+1].z)
			var entree := [a,b,axe[i].y,axe[i+1].y,1.0/maxf(.0001,a.distance_squared_to(b))]
			var debut := Vector2i(((a.min(b)-Vector2.ONE*5)/TAILLE_CASE).floor())
			var fin := Vector2i(((a.max(b)+Vector2.ONE*5)/TAILLE_CASE).floor())
			for z in range(debut.y,fin.y+1):
				for x in range(debut.x,fin.x+1):
					var id := Vector2i(x,z)
					if not segments.has(id):
						segments[id] = []
					segments[id].append(entree)


func profil_chemin(p: Vector2) -> Vector2:
	if p.x < -68 or p.x > 48 or p.y < -56 or p.y > 45:
		return Vector2(25,0)
	var meilleur := Vector2(25,0)
	var id := Vector2i((p/TAILLE_CASE).floor())
	for segment in segments.get(id,[]):
		var a: Vector2 = segment[0]
		var direction: Vector2 = segment[1]-a
		var t := clampf((p-a).dot(direction)*float(segment[4]),0,1)
		var d := p.distance_squared_to(a+direction*t)
		if d < meilleur.x:
			meilleur = Vector2(d,lerpf(segment[2],segment[3],t))
	meilleur.x = sqrt(meilleur.x)
	return meilleur


func hauteur(x: float,z: float) -> float:
	var h := super.hauteur(x,z)
	if x < -53 or x > -39 or z < -8 or z > 4:
		return h
	var t := plateau(Vector2(x,z),Vector2(-46,-1),Vector2(5.1,3.4))
	return lerpf(h,minf(h,8.05),t*.72)
