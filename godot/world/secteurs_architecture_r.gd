extends "res://godot/world/secteurs_vallee.gd"

var altitudes := PackedFloat32Array()


func pigment() -> ImageTexture:
	altitudes.resize(129*129)
	for z in range(129):
		for x in range(129):
			altitudes[z*129+x] = plan.hauteur(x*2.0-128,z*2.0-128)
	var resultat := super.pigment()
	altitudes.clear()
	return resultat


func altitude_pigment(p: Vector2) -> float:
	var grille := (p+Vector2.ONE*128)*.5
	var x := floori(grille.x)
	var z := floori(grille.y)
	var k := z*129+x
	var a := lerpf(altitudes[k],altitudes[k+1],grille.x-x)
	var b := lerpf(altitudes[k+129],altitudes[k+130],grille.x-x)
	return lerpf(a,b,grille.y-z)
