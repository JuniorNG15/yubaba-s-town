extends "res://godot/world/terrain_temoin.gd"

const COTE := 256
const SECTEUR := 64
const CHUTE := -77.0
const LIEUX := {
	"Maison": Vector2(-34,-13), "Marché": Vector2(-14,-5), "École": Vector2(-52,-20),
	"Atelier": Vector2(27,-10), "Dispensaire": Vector2(-30,30), "Puits": Vector2(-17,9)
}
const SENTIERS := [
	[Vector2(-66,-26),Vector2(-52,-17),Vector2(-39,-10),Vector2(-31,-9),Vector2(-23,-3),Vector2(-15,3)],
	[Vector2(-15,3),Vector2(-7,-2),Vector2(1,-3),Vector2(14,-3),Vector2(23,-4),Vector2(27,-6),Vector2(45,-15)],
	[Vector2(-15,3),Vector2(-20,13),Vector2(-23,23),Vector2(-30,33),Vector2(-37,43)],
	[Vector2(-15,3),Vector2(-20,-12),Vector2(-19,-30),Vector2(-15,-49),Vector2(-14,-66)],
]
const BOISEMENTS := [Vector2(-50,-50),Vector2(-49,25),Vector2(40,13),Vector2(33,-50),Vector2(-21,58),Vector2(68,38)]
const CRETES := [
	Vector3(-104,-86,42),Vector3(-94,-36,33),Vector3(-109,23,49),Vector3(-90,87,37),
	Vector3(77,-102,47),Vector3(103,-44,39),Vector3(94,13,33),Vector3(103,69,45),
	Vector3(-46,-119,32),Vector3(27,-118,31),Vector3(76,114,33)
]


func rive(z: float) -> float:
	return 9.0 + 7.5*sin(z*.047) + 3.2*sin(z*.109 + .6)


func largeur(z: float) -> float:
	return 3.3 + 1.0*sin(z*.087) + .65*sin(z*.052+.7)


func eau(z: float) -> float:
	return 2.1 - z*.019 + 7.6*(1.0-smoothstep(CHUTE-1.6,CHUTE+1.2,z))


func plateau(p: Vector2, centre: Vector2, rayons: Vector2) -> float:
	return 1.0-smoothstep(.66,1.36,((p-centre)/rayons).length())


func hauteur(x: float, z: float) -> float:
	var p := Vector2(x,z)
	var altitude := eau(z)+2.15
	for sommet in CRETES:
		var d := (p-Vector2(sommet.x,sommet.y)).length()/40.0
		altitude += sommet.z * (1.0-smoothstep(0.0,1.0,pow(d,.76)))
	altitude += 8.0*plateau(p,Vector2(-59,-19),Vector2(47,38))
	altitude += 4.0*plateau(p,Vector2(49,31),Vector2(31,47))
	altitude += bruit.get_noise_2d(x,z)*.58
	altitude = lerpf(altitude,7.4,plateau(p,Vector2(-44,-16),Vector2(18,10)))
	altitude = lerpf(altitude,3.85,plateau(p,Vector2(-15,3),Vector2(15,15)))
	altitude = lerpf(altitude,3.55,plateau(p,Vector2(26,-9),Vector2(10,7)))
	altitude = lerpf(altitude,3.8,plateau(p,Vector2(-30,30),Vector2(9,9)))
	var d_rive := absf(x-rive(z))
	var l := largeur(z)+ .25*bruit.get_noise_2d(x*3,z*3)
	var lit := eau(z)-1.52 + .72*smoothstep(0.0,l,d_rive)
	return lerpf(lit,altitude,smoothstep(l*.78,l+3.1,d_rive))


func hauteur_marche(x: float, z: float) -> float:
	if sur_pont(x,z):
		return 3.38
	return hauteur(x,z)


func sur_pont(x: float, z: float) -> bool:
	return absf(z-PONT_Z) <= 1.32 and absf(x-rive(PONT_Z)) < 7.4


func immerge(x: float, z: float) -> bool:
	return not sur_pont(x,z) and hauteur(x,z) < eau(z)+.16


func chemin(p: Vector2) -> float:
	var distance := maxf(0.0,p.distance_to(Vector2(-15,4))-4.9)
	for ligne in SENTIERS:
		for i in range(ligne.size()-1):
			distance = minf(distance,p.distance_to(Geometry2D.get_closest_point_to_segment(p,ligne[i],ligne[i+1])))
	return distance


func biome(p: Vector2) -> float:
	var valeur := 0.0
	for centre in BOISEMENTS:
		valeur = maxf(valeur,1.0-smoothstep(10.0,25.0,p.distance_to(centre)))
	return valeur


func teinte(p: Vector2,h: float) -> Color:
	var n := bruit.get_noise_2d(p.x*2.6,p.y*2.6)*.5+.5
	var herbe := Color("#526d38").lerp(Color("#779057"),n)
	herbe = herbe.lerp(Color("#38583e"),biome(p)*.68)
	herbe = herbe.lerp(Color("#777e74"),smoothstep(15,36,h))
	var terre := Color("#a17d55").lerp(Color("#bd9b6f"),n)
	var largeur_sentier := 1.45+.28*sin(p.y*.19+p.x*.31)+.14*n
	var sentier := 1.0-smoothstep(largeur_sentier,largeur_sentier+.58,chemin(p)+.31*n)
	var berge := 1.0-smoothstep(largeur(p.y),largeur(p.y)+2.55,absf(p.x-rive(p.y))+.5*n)
	return herbe.lerp(terre,maxf(sentier,berge))


func carre(origine: Vector2i, taille_carre := SECTEUR, pas := 2) -> ArrayMesh:
	var s := SurfaceTool.new()
	s.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cote := floori(float(taille_carre)/pas)+1
	for j in range(cote):
		for i in range(cote):
			var p := Vector2(origine+Vector2i(i*pas,j*pas))
			var h := hauteur(p.x,p.y)
			s.set_color(teinte(p,h).srgb_to_linear())
			s.set_uv((p+Vector2.ONE*128.0)/256.0)
			s.set_normal(Vector3(hauteur(p.x-1,p.y)-hauteur(p.x+1,p.y),2.0,hauteur(p.x,p.y-1)-hauteur(p.x,p.y+1)).normalized())
			s.add_vertex(Vector3(p.x,h,p.y))
	var milieu := cote*cote
	for j in range(cote-1):
		for i in range(cote-1):
			var k := j*cote+i
			var centre := Vector2(origine)+Vector2(i+.5,j+.5)*pas
			if raffiner_cellule(centre):
				var h := hauteur(centre.x,centre.y)
				s.set_color(teinte(centre,h).srgb_to_linear())
				s.set_uv((centre+Vector2.ONE*128.0)/256.0)
				s.set_normal(Vector3(hauteur(centre.x-1,centre.y)-hauteur(centre.x+1,centre.y),2.0,hauteur(centre.x,centre.y-1)-hauteur(centre.x,centre.y+1)).normalized())
				s.add_vertex(Vector3(centre.x,h,centre.y))
				for index in [k,k+1,milieu,k+1,k+cote+1,milieu,k+cote+1,k+cote,milieu,k+cote,k,milieu]:
					s.add_index(index)
				milieu += 1
				continue
			for index in [k,k+1,k+cote,k+1,k+cote+1,k+cote]:
				s.add_index(index)
	return s.commit()


func raffiner_cellule(_centre: Vector2) -> bool:
	return false
