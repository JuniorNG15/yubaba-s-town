extends RefCounted

const BASE := preload("res://assets/models/characters/CHR_Mara_02.glb")
# Tenue, complément, cheveux, format et couvre-chef.
const PROFILS := {
	"Tomas": ["#915537","#c59a64","#593c29",1.035,"coiffe"],
	"Ilse": ["#4e6996","#c4b7d4","#413347",.98,"beret"],
	"Bram": ["#8d6c45","#a0a570","#5e4a3b",1.07,"chapeau"],
	"Noa": ["#81689a","#b38e60","#594232",.91,"coiffe"],
	"Oren": ["#396968","#9aab78","#3d3a30",1.06,"bonnet"],
	"Silan": ["#8f4e53","#c39663","#706054",1.01,"beret"],
}


func modele(nom: String) -> Node3D:
	var profil: Array = PROFILS.get(nom,["#5b7777","#9f9378","#53473f",1.0,"coiffe"])
	var acteur := BASE.instantiate() as Node3D
	acteur.scale = Vector3.ONE*float(profil[3])
	for vue in acteur.find_children("*","MeshInstance3D",true,false):
		for i in range(vue.mesh.get_surface_count()):
			var origine: Material = vue.mesh.surface_get_material(i)
			if not origine is StandardMaterial3D:
				continue
			var teinte := ""
			match origine.resource_name:
				"sauge": teinte = profil[0]
				"sous_bois": teinte = Color(profil[0]).darkened(.27).to_html()
				"tissu", "enduit": teinte = profil[1]
				"encre", "bois_sombre": teinte = profil[2]
			if not teinte.is_empty():
				var mat := origine.duplicate() as StandardMaterial3D
				mat.albedo_color = Color(teinte)
				vue.set_surface_override_material(i,mat)
		vue.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return acteur


func accessoire(acteur: Node3D,nom: String) -> void:
	if not PROFILS.has(nom):
		return
	var profil: Array = PROFILS[nom]
	var skelette := acteur.find_children("*","Skeleton3D",true,false)[0] as Skeleton3D
	var attache := BoneAttachment3D.new()
	attache.bone_name = "Tete"
	skelette.add_child(attache)
	var coiffe := MeshInstance3D.new()
	var forme := CylinderMesh.new()
	forme.radial_segments = 12
	match profil[4]:
		"chapeau":
			forme.top_radius = .155
			forme.bottom_radius = .262
			forme.height = .135
		"bonnet":
			forme.top_radius = .093
			forme.bottom_radius = .187
			forme.height = .175
		"beret":
			forme.top_radius = .175
			forme.bottom_radius = .214
			forme.height = .088
		_:
			forme.top_radius = .13
			forme.bottom_radius = .168
			forme.height = .086
	coiffe.mesh = forme
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(profil[1])
	mat.roughness = .9
	coiffe.material_override = mat
	coiffe.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var repere := skelette.global_transform * skelette.get_bone_global_rest(skelette.find_bone("Tete"))
	coiffe.transform = repere.affine_inverse() * (acteur.global_transform * Transform3D(Basis.IDENTITY,Vector3(0,1.90,.015)))
	attache.add_child(coiffe)
