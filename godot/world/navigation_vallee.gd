extends "res://godot/world/navigation_temoin.gd"


func construire(terrain: RefCounted, obstacles: Array[Rect2]) -> void:
	var id := 0
	for z in range(-126,127,2):
		for x in range(-126,127,2):
			var p := Vector2(x,z)
			if terrain.immerge(x,z) or obstacles.any(func(rect: Rect2) -> bool: return rect.has_point(p)):
				continue
			var altitude: float = terrain.hauteur_marche(x,z)
			if altitude > 21:
				continue
			var poids: float = 1.0 + minf(terrain.chemin(p),7)*.12
			graphe.add_point(id,Vector3(x,altitude,z),poids)
			ids[Vector2i(x,z)] = id
			id += 1
	for p in ids:
		for d in [Vector2i(2,0),Vector2i(0,2),Vector2i(2,2),Vector2i(-2,2)]:
			var voisin: Vector2i = p+d
			if not ids.has(voisin):
				continue
			if d.x != 0 and d.y != 0 and (not ids.has(p+Vector2i(d.x,0)) or not ids.has(p+Vector2i(0,d.y))):
				continue
			var a: Vector3 = graphe.get_point_position(ids[p])
			var b: Vector3 = graphe.get_point_position(ids[voisin])
			if absf(a.y-b.y) <= 1.45:
				graphe.connect_points(ids[p],ids[voisin])


func trajet(depart: Vector3, arrivee: Vector3) -> PackedVector3Array:
	var a := graphe.get_closest_point(depart)
	var b := graphe.get_closest_point(arrivee)
	if a == -1 or b == -1 or graphe.get_point_position(b).distance_to(arrivee) > 2.55:
		return PackedVector3Array()
	var chemin := graphe.get_point_path(a,b)
	if not chemin.is_empty():
		chemin.append(arrivee)
	return chemin
