extends RefCounted

const ROCHE := preload("res://assets/models/nature/NAT_Rock_01.glb")


func installer(parent: Node3D,plan: RefCounted) -> void:
	var strip := SurfaceTool.new()
	strip.begin(Mesh.PRIMITIVE_TRIANGLES)
	var lignes := 257*2
	for i in range(lignes+1):
		var z := i*.5-128.0
		var largeur: float = plan.largeur(z)+1.5
		var chute := 1.0-smoothstep(1.9,7.5,absf(z-plan.CHUTE))
		for j in range(5):
			var u := j*.25
			strip.set_uv(Vector2(u,z))
			strip.set_color(Color(chute,0,0))
			strip.add_vertex(Vector3(plan.rive(z)+(u*2-1)*largeur,plan.eau(z),z))
	for i in range(lignes):
		for j in range(4):
			var k := i*5+j
			for index in [k,k+1,k+5,k+1,k+6,k+5]:
				strip.add_index(index)
	strip.generate_normals()
	var eau := MeshInstance3D.new()
	eau.name = "CoursEauEtChute"
	eau.mesh = strip.commit()
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://godot/world/eau_vallee.gdshader")
	eau.material_override = mat
	eau.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(eau)
	for i in range(10):
		var z: float = plan.CHUTE + (i/2)*2.2-5.0
		var x: float = plan.rive(z) + (-1 if i%2==0 else 1)*(plan.largeur(z)+.65)
		var pierre := ROCHE.instantiate() as Node3D
		pierre.position = Vector3(x,plan.hauteur(x,z),z)
		pierre.scale = Vector3(2.2,2.7,2.8)
		pierre.rotation.y = i*.71
		parent.add_child(pierre)
