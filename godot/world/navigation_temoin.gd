extends RefCounted

var graphe := AStar3D.new()
var ids := {}


func construire(terrain: RefCounted, obstacles: Array[Rect2]) -> void:
	for z in range(-terrain.taille / 2 + 2, terrain.taille / 2 - 1):
		for x in range(-terrain.taille / 2 + 2, terrain.taille / 2 - 1):
			var p := Vector2(x, z)
			if obstacles.any(func(rect: Rect2) -> bool: return rect.has_point(p)):
				continue
			var hauteur: float = terrain.hauteur_marche(x, z)
			if hauteur < -0.48:
				continue
			var id := int(graphe.get_available_point_id())
			graphe.add_point(id, Vector3(x, hauteur, z))
			ids[Vector2i(x, z)] = id
	for p in ids:
		for decalage in [Vector2i.RIGHT, Vector2i.DOWN, Vector2i(1,1), Vector2i(-1,1)]:
			var voisin: Vector2i = p + decalage
			if not ids.has(voisin):
				continue
			if decalage.x != 0 and decalage.y != 0 and (not ids.has(p+Vector2i(decalage.x,0)) or not ids.has(p+Vector2i(0,decalage.y))):
				continue
			var a: Vector3 = graphe.get_point_position(ids[p])
			var b: Vector3 = graphe.get_point_position(ids[voisin])
			if absf(a.y-b.y) < 0.8:
				graphe.connect_points(ids[p], ids[voisin])


func trajet(depart: Vector3, arrivee: Vector3) -> PackedVector3Array:
	var a := graphe.get_closest_point(depart)
	var b := graphe.get_closest_point(arrivee)
	if a == -1 or b == -1 or graphe.get_point_position(b).distance_to(arrivee) > 1.2:
		return PackedVector3Array()
	var chemin := graphe.get_point_path(a, b)
	if not chemin.is_empty():
		chemin.append(arrivee)
	return chemin
