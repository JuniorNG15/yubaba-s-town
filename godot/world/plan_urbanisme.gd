extends "res://godot/world/plan_vallee.gd"

# Coordonnées X/Z, demi-emprise, altitude de plateforme, entrée X/Z.
const PARCELLES := {
	"H01": [Vector2(-34,-13),Vector2(3.1,2.7),8.25,Vector2(-34,-10)],
	"H02": [Vector2(-42.5,-8.7),Vector2(2.45,2.15),8.45,Vector2(-42,-12)],
	"H03": [Vector2(-45.65,-20.4),Vector2(2.5,2.5),8.9,Vector2(-46,-17)],
	"H04": [Vector2(-38.4,-23.6),Vector2(2.7,2.35),9.0,Vector2(-39,-20)],
	"H05": [Vector2(-28,-11),Vector2(2.2,2.2),7.1,Vector2(-28,-8)],
	"H06": [Vector2(-24,4),Vector2(2.3,2.6),4.15,Vector2(-21,4)],
	"H07": [Vector2(-23,13),Vector2(2.6,2.2),3.9,Vector2(-20,13)],
	"H08": [Vector2(-12,14),Vector2(2.4,2.4),3.8,Vector2(-12,11)],
	"ECO": [Vector2(-52,-20),Vector2(3.1,2.6),9.25,Vector2(-52,-17)],
	"DSP": [Vector2(-30,30),Vector2(3.1,2.6),3.8,Vector2(-30,33)],
	"ATL": [Vector2(27,-10),Vector2(3.1,2.5),3.55,Vector2(27,-7)],
	"M01": [Vector2(-14,-5),Vector2(2.9,2.4),3.85,Vector2(-14,-2)],
	"M02": [Vector2(-18,-4.8),Vector2(1.0,1.2),3.85,Vector2(-18,-3.3)],
	"M03": [Vector2(-8,5),Vector2(1.15,1.0),3.85,Vector2(-9.5,5)],
	"M04": [Vector2(-8,9),Vector2(1.15,1.0),3.85,Vector2(-9.5,9)],
	"PUI": [Vector2(-17,9),Vector2(1.25,1.25),3.85,Vector2(-17,7.4)],
}
const ORIENTATIONS := {"H02":.084,"H03":-.06,"H04":.13,"H05":-.07,"H06":.1,"H07":-.095,"H08":.11}

const JARDINS := [Rect2(-46,-29,6,4),Rect2(-26,16,6,3),Rect2(30,-12,5,5)]
const PLACE := Vector2(-14,4)
const ROUTES := [
	[Vector3(-59,9.6,-20),Vector3(-52,9.2,-17),Vector3(-45,8.8,-15),Vector3(-42,8.45,-12),Vector3(-37,8.3,-10),Vector3(-34,8.25,-10),Vector3(-28,7.1,-8),Vector3(-23,6,-5),Vector3(-23,5,-1),Vector3(-20,4,2),Vector3(-14,3.85,4)],
	[Vector3(-14,3.85,4),Vector3(-10,3.8,1),Vector3(-5,3.75,-2),Vector3(1,3.5,-3),Vector3(14,3.45,-3),Vector3(20,3.5,-4),Vector3(27,3.55,-7),Vector3(39,4,-10)],
	[Vector3(-14,3.85,4),Vector3(-19,3.85,10),Vector3(-20,3.9,14),Vector3(-23,3.85,23),Vector3(-30,3.8,33),Vector3(-34,4.1,38)],
	[Vector3(-20,4,2),Vector3(-20,4.4,-9),Vector3(-18,4.7,-20),Vector3(-19,4.9,-36),Vector3(-17,5.2,-50)],
	[Vector3(-46,8.8,-15),Vector3(-46,8.9,-17),Vector3(-41,9,-19),Vector3(-39,9,-20)],
	[Vector3(-19,3.85,10),Vector3(-15,3.85,11),Vector3(-12,3.8,11),Vector3(-9,3.85,9)],
]

var axes: Array[PackedVector3Array] = []


func _init() -> void:
	for ligne in ROUTES:
		var courbe := Curve3D.new()
		courbe.bake_interval = 2.1
		for i in range(ligne.size()):
			var p: Vector3 = ligne[i]
			var tangente: Vector3 = (ligne[mini(i+1,ligne.size()-1)]-ligne[maxi(i-1,0)])*.16
			tangente.y = 0
			courbe.add_point(p,-tangente,tangente)
		axes.append(courbe.get_baked_points())


func profil_chemin(p: Vector2) -> Vector2:
	var meilleur := Vector2(25,0)
	if p.x < -68 or p.x > 48 or p.y < -56 or p.y > 45:
		return meilleur
	for axe in axes:
		for i in range(axe.size()-1):
			var a := Vector2(axe[i].x,axe[i].z)
			var b := Vector2(axe[i+1].x,axe[i+1].z)
			var q := Geometry2D.get_closest_point_to_segment(p,a,b)
			var d := p.distance_squared_to(q)
			if d < meilleur.x:
				meilleur = Vector2(d,lerpf(axe[i].y,axe[i+1].y,a.distance_to(q)/maxf(.01,a.distance_to(b))))
	meilleur.x = sqrt(meilleur.x)
	return meilleur


func chemin(p: Vector2) -> float:
	return minf(profil_chemin(p).x,maxf(0.0,(p-PLACE).length()-5.35))


func hauteur(x: float,z: float) -> float:
	var p := Vector2(x,z)
	var h := super.hauteur(x,z)
	var d := absf(x-rive(z))
	if absf(z) < 20 and d < largeur(z)+6:
		var profil := lerpf(eau(z)-.85,h,smoothstep(largeur(z)-.5,largeur(z)+4.3,d))
		h = lerpf(h,profil,(1.0-smoothstep(10,20,absf(z)))*.52)
	if d < largeur(z)+.5:
		return h
	var route := profil_chemin(p)
	if route.x < 4.9:
		h = lerpf(h,route.y,1.0-smoothstep(1.3,4.9,route.x))
	# Échancrure devant la Maison, entre le chemin et le soutènement aval.
	var parvis := plateau(p,Vector2(-35,-4.5),Vector2(7.5,7.2))
	h = lerpf(h,minf(h,7.45),parvis)
	h = lerpf(h,3.85,plateau(p,PLACE,Vector2(7,6.7)))
	if p.x < -58 or p.x > 34 or p.y < -29 or p.y > 36:
		return h
	var poids_total := 0.0
	var altitudes := 0.0
	var poids_max := 0.0
	for code in PARCELLES:
		var parcelle: Array = PARCELLES[code]
		var q: Vector2 = (p-Vector2(parcelle[0])).rotated(-float(ORIENTATIONS.get(code,0.0))).abs()-Vector2(parcelle[1])
		var distance := Vector2(maxf(q.x,0),maxf(q.y,0)).length()+minf(maxf(q.x,q.y),0)
		if distance <= .18:
			return parcelle[2]
		var poids := 1.0-smoothstep(.18,3.25,distance)
		var priorite := pow(poids,12)
		poids_total += priorite
		altitudes += float(parcelle[2])*priorite
		poids_max = maxf(poids_max,poids)
	if poids_total > 1e-20:
		h = lerpf(h,altitudes/poids_total,poids_max)
	return h


func biome(p: Vector2) -> float:
	var lisiere := bruit.get_noise_2d(p.x*2.5,p.y*2.5)
	var base := super.biome(p+Vector2(5*sin(p.y*.14),4*cos(p.x*.17)))
	return clampf(base+base*lisiere*.57,0,1)


func exclut_vegetation(p: Vector2) -> bool:
	if p.distance_to(PLACE)<8:
		return true
	for parcelle in PARCELLES.values():
		if Rect2(Vector2(parcelle[0])-Vector2(parcelle[1]),Vector2(parcelle[1])*2).grow(1.5).has_point(p):
			return true
	return false


func raffiner_cellule(centre: Vector2) -> bool:
	return Rect2(-57,-28,37,34).has_point(centre)
