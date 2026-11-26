"""Generate the first Organic Cozy Fantasy models in Blender background mode."""

import argparse
import json
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[3]
PALETTE = json.loads((ROOT / "assets/materials/organic_cozy_fantasy.json").read_text())


def material(name, color, roughness=0.86):
    def linear(c):
        c /= 255
        return c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    rgba = (*[linear(int(color[i:i+2], 16)) for i in (1, 3, 5)], 1.0)
    result = bpy.data.materials.new(name)
    result.diffuse_color = rgba
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Roughness"].default_value = roughness
    return result


def materials():
    colors = {name: color for collection in PALETTE.values() for name, color in collection.items()}
    colors.update(pierre="#827B6A", mortier="#645D51", tissu="#EFE0C1", sauge="#A4B185",
                  peau="#D99675", encre="#3F302D", fruit="#DA904C")
    return {name: material(name, color) for name, color in colors.items()}


class Atelier:
    def __init__(self, seed, toiture):
        self.rng = random.Random(seed)
        self.m = materials()
        self.toiture = toiture

    def finish(self, name, mat):
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(self.m[mat])
        return obj

    def box(self, name, p, dimensions, mat, bevel=0.025):
        bpy.ops.mesh.primitive_cube_add(size=1, location=p)
        obj = self.finish(name, mat)
        obj.dimensions = dimensions
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if bevel:
            mod = obj.modifiers.new("Arêtes artisanales", "BEVEL")
            mod.width, mod.segments = bevel, 1
            bpy.ops.object.modifier_apply(modifier=mod.name)
        return obj

    def gem(self, name, p, dimensions, mat, detail=2, irregularity=0.0):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=1, location=p)
        obj = self.finish(name, mat)
        for vertex in obj.data.vertices:
            factor = self.rng.uniform(1-irregularity, 1+irregularity)
            for index in range(3):
                vertex.co[index] *= dimensions[index] * factor
        return obj

    def beam(self, name, start, end, width, mat="bois", top=0.83, sides=7):
        vector = Vector(end) - Vector(start)
        bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=width, radius2=width*top,
                                       depth=vector.length, location=(Vector(start)+Vector(end))/2)
        obj = self.finish(name, mat)
        obj.rotation_euler = vector.to_track_quat("Z", "Y").to_euler()
        return obj

    def mesh(self, name, vertices, faces, mats, colors=None):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        for mat in mats:
            mesh.materials.append(self.m[mat])
        for polygon, index in zip(mesh.polygons, colors or []):
            polygon.material_index = index
        return obj

    def marker(self, name, position):
        obj = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(obj)
        obj.location = position

    def roof(self, name, span, rise, eaves, length, mat, cloth=False):
        # Shared vertices across the organic profile, with a continuous color pattern.
        columns, rows = (12, 12) if cloth else (12, 6) if length < 0.5 else (24, 20)
        vertices, faces, colors = [], [], []
        for row in range(rows+1):
            v = 2*row/rows-1
            for column in range(columns+1):
                u = 2*column/columns-1
                profile = (1-abs(u))**0.83 if cloth else 1-abs(u)**0.8
                z = eaves + rise*profile + 0.06*math.sin(3*v+u)
                z += 0.022*math.sin(column*math.pi/2)
                vertices.append((u*span, v*length, z))
        for row in range(rows):
            for column in range(columns):
                i = row*(columns+1)+column
                faces.append((i, i+1, i+columns+2, i+columns+1))
                colors.append((column//2)%2 if cloth else int(self.rng.random()<0.22))
        obj = self.mesh(name, vertices, faces, [mat, "terracotta" if cloth else "ombre_tuile"], colors)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        solid = obj.modifiers.new("Épaisseur", "SOLIDIFY")
        solid.thickness = 0.035 if cloth else 0.115
        bpy.ops.object.modifier_apply(modifier=solid.name)

    def house(self):
        self.box("Soubassement", (0, 0, .21), (3.9, 3.15, .42), "mortier", .09)
        self.box("Murs enduits", (0, 0, 1.26), (3.62, 2.82, 2.08), "enduit", .10)
        for side in (-1, 1):
            for i in range(9):
                self.gem("Moellon", (-1.72+i*.43, side*1.49, .22), (.27, .16, .16), "pierre", 1, .14)
            for i in range(7):
                self.gem("Moellon", (side*1.85, -1.3+i*.43, .19), (.16, .27, .17), "pierre", 1, .13)
        for x in (-1.66, 1.66):
            for y in (-1.43, 1.43):
                self.beam("Poteau", (x,y,.31), (x+.065,y,2.31), .115)
        for y in (-1.46, 1.46):
            self.box("Sablière", (0,y,2.24), (3.62,.16,.19), "bois")
            for a,b in [((-1.65,y,.65),(-.78,y,1.43)), ((1.65,y,.65),(.87,y,1.37))]:
                self.beam("Décharge",a,b,.07)
        for x in (-1.22, 1.14):
            self.window(x,-1.46,1.52)
        self.window(.75,1.46,1.5)
        self.box("Ouverture", (-.10,-1.44,1.18), (1.08,.19,1.75), "bois_sombre", .10)
        for ix in range(5):
            self.box("Planche", (-.48+.19*ix,-1.56,1.18), (.184,.11,1.58), "bois", .017)
        self.gem("Poignée", (.22,-1.64,1.12), (.065,.047,.055), "ocre", 1)
        self.box("Marche", (-.10,-1.71,.15), (1.28,.47,.3), "pierre", .065)
        self.roof("Tuiles continues", 2.22, 1.16, 2.28, 1.76, self.toiture)
        for y in (-1.4,1.4):
            dessus = []
            for i in range(25):
                x = (i - 12) * 1.81 / 12
                u = x / 2.22
                z = 2.28 + 1.16 * (1 - abs(u)**.8) + .06 * math.sin(3*y/1.76 + u)
                dessus.append((x, y, z - .13))
            bord = [(-1.81, y, 2.20), (1.81, y, 2.20), *reversed(dessus)]
            face = tuple(range(len(bord)))
            self.mesh("Pignon", bord, [face if y < 0 else face[::-1]], ["enduit"])
        self.beam("Faîtière", (0,-1.76,3.44), (0,1.76,3.51), .105,"ombre_tuile")
        self.roof("Marquise", .73,.24,1.95,.36,"ocre")
        marquee = bpy.data.objects["Marquise"]
        marquee.location = (-.11,-1.72,0)
        self.box("Cheminée", (.79,.59,3.08), (.47,.53,1.24), "pierre", .06)
        self.box("Couronnement", (.79,.59,3.75), (.57,.63,.16), "mortier", .04)
        self.box("Jardinière", (1.19,-1.62,1.1), (.78,.26,.18), "bois_clair")
        for i in range(6):
            self.gem("Feuille", (.9+i*.12,-1.63,1.24), (.105,.12,.19), "feuillage", 1,.18)
        self.marker("Entrance", (-.10,-1.74,0))
        self.marker("Arrival", (-.10,-2.45,0))

    def window(self,x,y,z):
        self.box("Cadre", (x,y,z), (.74,.14,.76), "bois_sombre", .06)
        facade = y + math.copysign(.085,y)
        self.box("Vitrage ambré", (x,facade,z), (.56,.045,.54), "lumiere_chaude")
        self.box("Croisée", (x,facade+math.copysign(.03,y),z), (.065,.047,.55), "bois")
        self.box("Traverse", (x,facade+math.copysign(.03,y),z), (.58,.047,.065), "bois")

    def crate(self, origin=(0,0,0)):
        x,y,z=origin
        self.box("Caisse", (x,y,z+.24), (.65,.49,.44), "bois",.038)
        for i in range(3):
            self.box("Latte", (x,y-.255,z+.09+i*.145), (.66,.044,.113), "bois_clair",.014)
        for sign in (-1,1):
            self.box("Montant", (x+sign*.30,y-.285,z+.24), (.09,.048,.5), "bois_sombre",.012)

    def market(self):
        for x in (-2.0,2.0):
            for y in (-1.21,1.21):
                self.box("Dé de pierre", (x,y,.13), (.38,.39,.26), "pierre",.06)
                self.beam("Poteau", (x,y,.17), (x+.08,y,2.55), .135)
                self.beam("Contrefiche", (x,y,1.97), (x*.73,y,2.66), .085)
        for y in (-1.21,1.21):
            self.box("Poutre", (0,y,2.58), (4.41,.21,.24), "bois_sombre",.045)
        self.roof("Auvent cousu",2.33,.65,2.57,1.54,"tissu",True)
        for x in (-2.29,2.29):
            for y in (-1.45,1.45):
                self.gem("Nœud textile", (x,y,2.6), (.11,.12,.11), "sauge",1)
        self.box("Dessus du comptoir", (0,-.72,.99), (3.35,.68,.15), "bois_clair",.045)
        for i in range(14):
            self.box("Bardage", (-1.53+i*.235,-1.01,.53), (.218,.115,.89), "bois",.018)
        self.crate((-1.44,-1.49,0))
        self.crate((1.43,-1.54,0))
        for index, x in enumerate((-.93,0,.94)):
            self.gem("Panier tressé", (x,-.73,1.12), (.33,.24,.16), "ocre",2)
            for i in range(7):
                angle = i*2.39996
                self.gem("Produit", (x+.20*math.cos(angle),-.73+.135*math.sin(angle),1.26),
                         (.08,.075,.079), ("fruit","terracotta","jeune_pousse")[index],1,.08)
        self.box("Enseigne", (0,-1.46,2.19), (1.3,.14,.43), "bois_sombre",.055)
        self.box("Cartouche", (0,-1.545,2.19), (1.15,.045,.30), "tissu",.036)
        self.marker("Waiting", (1.55,-2.15,0))
        self.marker("Arrival", (0,-2.6,0))
        self.marker("Closure", (0,-1.58,2.34))

    def lantern(self):
        self.beam("Montant", (0,0,0), (.055,0,1.82), .075)
        self.beam("Potence", (.05,0,1.81), (.49,0,1.78), .053)
        self.beam("Suspente", (.43,0,1.8), (.43,0,1.57), .022)
        self.box("Lanterne", (.43,0,1.43), (.22,.22,.30), "lumiere_chaude",.037)
        for z in (1.23,1.61):
            self.box("Cerclage", (.43,0,z), (.31,.31,.085), "bois_sombre",.032)

    def fence(self):
        for x in (-.78,.78):
            self.beam("Piquet", (x,0,0), (x+.04,.04,1.02), .085)
        for z in (.37,.67):
            obj=self.box("Lisse", (0,0,z), (1.67,.115,.145), "bois_clair",.025)
            obj.rotation_euler[1]=self.rng.uniform(-.045,.045)

    def tree(self):
        self.beam("Tronc", (0,0,0), (.13,.06,2.4), .25,top=.46)
        for i in range(5):
            angle=i*2.4
            x,y=.82*math.cos(angle),.75*math.sin(angle)
            self.beam("Branche", (0.08,0,1.25+i*.145), (x,y,2.78+i*.19), .085,top=.43)
            self.gem("Couronne", (x,y,2.8+i*.21), (1.03,.92,1.05),
                     ("feuillage","sous_bois","herbe")[i%3],2 if i == 0 else 3,.12)
        self.gem("Cime", (.04,.11,3.94), (.88,.87,1.02), "herbe",3,.13)

    def rock(self):
        self.gem("Roche", (0,0,.34), (.68,.49,.42), "pierre",2,.2)
        self.gem("Lichen", (-.12,-.04,.61), (.37,.32,.16), "sous_bois",2,.15)

    def mara(self):
        # Torso and clothing use shaped volumes. Joint weights and acting clips
        # remain a separate mesh and rig pass after silhouette review.
        torso=self.gem("Tunique", (0,0,1.09), (.29,.195,.33), "sauge",3,.015)
        for v in torso.data.vertices:
            v.co.x *= 1.03 if v.co.z<0 else .86
        self.gem("Tablier", (0,-.144,.93), (.206,.08,.262), "enduit",3)
        self.gem("Tête", (0,-.015,1.62), (.254,.207,.283), "peau",4)
        self.gem("Cheveux", (0,.045,1.735), (.265,.216,.197), "bois_sombre",3)
        self.gem("Chignon", (.06,.216,1.79), (.134,.13,.137), "bois_sombre",3)
        for sign in (-1,1):
            self.gem("Mèche", (sign*.193,-.117,1.743), (.098,.064,.135), "bois_sombre",3)
            self.gem("Oreille", (sign*.246,-.015,1.59), (.043,.048,.069), "peau",2)
            self.gem("Œil", (sign*.093,-.207,1.655), (.037,.023,.029), "encre",2)
            self.gem("Éclat", (sign*.093+.009,-.228,1.665), (.009,.005,.009), "tissu",1)
            self.gem("Sourcil", (sign*.091,-.204,1.711), (.052,.015,.012), "bois_sombre",2)
            self.gem("Manche", (sign*.282,0,1.21), (.109,.119,.194), "sauge",3)
            self.gem("Avant-bras", (sign*.353,-.027,.988), (.064,.061,.158), "peau",3)
            self.gem("Main", (sign*.367,-.047,.864), (.061,.052,.075), "peau",3)
            self.gem("Jambe", (sign*.121,.005,.55), (.099,.115,.37), "sous_bois",3)
            self.gem("Chaussure", (sign*.126,-.074,.102), (.118,.182,.101), "bois_sombre",3)
        self.gem("Nez", (0,-.229,1.603), (.044,.043,.051), "peau",3)
        self.gem("Bouche", (.012,-.204,1.54), (.047,.018,.011), "ombre_tuile",2)
        self.gem("Foulard", (0,-.023,1.365), (.146,.135,.066), "tissu",3)
        self.beam("Sangle", (-.2,-.15,1.32), (.226,-.187,.89), .027)
        self.box("Sacoche", (.212,-.16,.83), (.29,.15,.25), "bois",.054)
        self.box("Rabat", (.212,-.253,.872), (.245,.049,.13), "ocre",.032)


CATALOGUE = {
    "BLD_House_01": ("buildings", "house"), "BLD_Market_01": ("buildings", "market"),
    "CHR_Mara_01": ("characters", "mara"), "PROP_Lantern_01": ("props", "lantern"),
    "PROP_Fence_01": ("props", "fence"), "PROP_Crate_01": ("props", "crate"),
    "NAT_Tree_01": ("nature", "tree"), "NAT_Rock_01": ("nature", "rock"),
}


def regrouper(objets, name):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objets:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objets[0]
    bpy.ops.object.join()
    objets[0].name = name
    return objets[0]


def poids_mara(obj):
    def ajouter(nom, index, poids):
        groupe = obj.vertex_groups.get(nom) or obj.vertex_groups.new(name=nom)
        groupe.add([index], poids, "REPLACE")

    for vertex in obj.data.vertices:
        p = obj.matrix_world @ vertex.co
        cote = ".L" if p.x > 0 else ".R"
        if obj.name.startswith(("Manche", "Avant-bras", "Main")):
            amont, aval, milieu, largeur = "Bras" + cote, "AvantBras" + cote, 1.1, .18
        elif obj.name.startswith(("Jambe", "Chaussure")):
            amont, aval, milieu, largeur = "Cuisse" + cote, "Tibia" + cote, .51, .21
        else:
            ajouter("Tete" if obj.location.z > 1.47 else "Buste", vertex.index, 1.0)
            continue
        ratio = max(0.0, min(1.0, (p.z - milieu) / largeur + .5))
        ajouter(amont, vertex.index, ratio)
        ajouter(aval, vertex.index, 1.0 - ratio)


def animer_mara(mesh):
    armature = bpy.data.armatures.new("Mara")
    rig = bpy.data.objects.new("Rig_Mara", armature)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")

    def os(nom, debut, fin, parent=None):
        bone = armature.edit_bones.new(nom)
        bone.head, bone.tail = debut, fin
        if parent:
            bone.parent = armature.edit_bones[parent]

    os("Racine", (0,0,0), (0,0,.83))
    os("Buste", (0,0,.83), (0,0,1.4), "Racine")
    os("Tete", (0,0,1.4), (0,0,1.84), "Buste")
    for signe, cote in [(1, ".L"), (-1, ".R")]:
        os("Bras"+cote, (signe*.23,0,1.34), (signe*.34,-.02,1.10), "Buste")
        os("AvantBras"+cote, (signe*.34,-.02,1.10), (signe*.37,-.05,.84), "Bras"+cote)
        os("Cuisse"+cote, (signe*.12,0,.89), (signe*.12,.01,.51), "Racine")
        os("Tibia"+cote, (signe*.12,.01,.51), (signe*.12,0,.11), "Cuisse"+cote)
    bpy.ops.object.mode_set(mode="OBJECT")
    mesh.parent = rig
    modificateur = mesh.modifiers.new("Déformation", "ARMATURE")
    modificateur.object = rig
    rig.animation_data_create()
    bpy.context.scene.render.fps = 24
    poses = {
        "Idle": ({}, {"Buste": (.03,0,.025), "Tete": (0,.06,0)}, {}),
        "Walk": ({"Cuisse.L": (.32,0,0), "Cuisse.R": (-.24,0,0), "Tibia.R": (-.32,0,0), "Bras.L": (-.16,0,0), "Bras.R": (.16,0,0)},
                 {"Cuisse.L": (-.24,0,0), "Cuisse.R": (.32,0,0), "Tibia.L": (-.32,0,0), "Bras.L": (.16,0,0), "Bras.R": (-.16,0,0)},
                 {"Cuisse.L": (.32,0,0), "Cuisse.R": (-.24,0,0), "Tibia.R": (-.32,0,0), "Bras.L": (-.16,0,0), "Bras.R": (.16,0,0)}),
        "Talk": ({}, {"Tete": (.08,.10,0), "Bras.R": (.31,.02,.14), "AvantBras.R": (.34,0,0)}, {}),
    }
    for nom, mouvements in poses.items():
        action = bpy.data.actions.new(nom)
        rig.animation_data.action = action
        for frame, angles in zip((1, 13, 25), mouvements):
            for bone in rig.pose.bones:
                bone.rotation_mode = "XYZ"
                bone.rotation_euler = angles.get(bone.name, (0,0,0))
                bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone.name)
        piste = rig.animation_data.nla_tracks.new()
        piste.name = nom
        piste.strips.new(nom, 1, action)
        rig.animation_data.action = None
    bpy.context.scene.frame_set(1)


def produire(identifier, seed, output, toiture):
    category, generator = CATALOGUE[identifier]
    source = output / "source/blender" / category / (identifier + ".blend")
    model = output / "models" / category / (identifier + ".glb")
    if source.exists() or model.exists():
        raise FileExistsError(f"export existant pour {identifier}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    atelier = Atelier(seed, toiture)
    getattr(atelier, generator)()
    # Merge static pieces by palette entry. Preserve multi-material surfaces and markers.
    by_material = {}
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH" and len(obj.data.materials) == 1:
            by_material.setdefault(obj.data.materials[0].name, []).append(obj)
    if generator == "mara":
        meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
        bpy.context.view_layer.update()
        for obj in meshes:
            poids_mara(obj)
            if obj.data.materials[0].name in {"peau", "sauge", "enduit", "bois_sombre", "sous_bois"}:
                for face in obj.data.polygons:
                    face.use_smooth = True
        personnage = regrouper(meshes, "Mesh_Mara")
    else:
        for mat, objects in by_material.items():
            regrouper(objects, f"Mesh_{mat}")
    bpy.context.scene.cursor.location = (0,0,0)
    for obj in bpy.context.scene.objects:
        obj.select_set(obj.type == "MESH")
    bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    if generator == "mara":
        animer_mara(personnage)
    source.parent.mkdir(parents=True, exist_ok=True)
    model.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    result = bpy.ops.export_scene.gltf(filepath=str(model), export_format="GLB", export_yup=True,
                                       export_extras=True, export_animation_mode="NLA_TRACKS")
    if result != {"FINISHED"}:
        raise RuntimeError(f"export échoué pour {identifier}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", nargs="*", metavar="IDENTIFIANT")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--toiture", choices=("terracotta", "ocre", "ardoise"), default="terracotta")
    parser.add_argument("--output", type=Path, default=ROOT / "assets")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    for identifier in args.assets or CATALOGUE:
        if identifier not in CATALOGUE:
            parser.error(f"identifiant inconnu : {identifier}")
        produire(identifier, args.seed, args.output.resolve(), args.toiture)


if __name__ == "__main__":
    main()
