"""Generate the hand-painted atlas and three 05B.1-R houses with Blender."""
import argparse
import math
from pathlib import Path
import sys
import time

import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from produce_architecture import Architecture, base


PALETTE = [
    ("#D8C0A0", "stucco"), ("#805034", "wood"), ("#4C3529", "wood"),
    ("#987054", "wood"), ("#AA573E", "tile"), ("#C07452", "tile"), ("#864834", "tile"),
    ("#4F7A91", "tile"), ("#668A99", "tile"), ("#3D5869", "tile"),
    ("#929087", "stone"), ("#716B60", "stone"), ("#889B59", "leaf"),
    ("#AD8253", "glass"), ("#B08D55", "wood"), ("#647987", "wood"),
]
CASES = {
    "enduit":0, "bois":1, "bois_sombre":2, "bois_clair":3,
    "terracotta":4, "tuile_claire":5, "tuile_sombre":6,
    "ardoise":7, "ardoise_claire":8, "ardoise_sombre":9,
    "pierre":10, "mortier":11, "feuillage":12, "lumiere_chaude":13, "ocre":14, "volet_patine":15,
}


def peindre_atlas(chemin):
    taille = 512
    atlas = np.ones((taille,taille,4),dtype=np.float32)
    y,x = np.mgrid[:128,:128]/128
    for i,(hex_code,style) in enumerate(PALETTE):
        base_rgb = np.array([int(hex_code[j:j+2],16)/255 for j in (1,3,5)])
        coups = .028*np.sin(37*x+25*y) + .018*np.cos(103*x-38*y) + .017*np.sin(161*x+143*y)
        larges = .05*np.sin(13*x+8*y)+.034*np.cos(21*y-9*x)
        if style=="wood":
            modulation = coups*.45 + larges*.55 + .13*np.sin(59*x+2*np.sin(8*y)+.32*np.cos(16*y))
            modulation -= .086*(np.sin(180*x+1.3*np.sin(7*y))>.89)
        elif style=="tile":
            modulation = coups*.55+larges*1.16+.073*np.cos(y*19+4*x)
        elif style=="stone":
            modulation = coups*.82+larges*.76 + .045*np.cos(28*x+19*y)
        elif style=="glass":
            modulation = .08*x-.038*y + .038*np.sin(2*y+1.9*x)
        else:
            modulation = coups*.48 + larges*.91
        px,py = (i%4)*128,(i//4)*128
        atlas[py:py+128,px:px+128,:3] = np.clip(base_rgb*(1+modulation[:,:,None]),0,1)
    image = bpy.data.images.new("Architecture • atlas peint 512",width=taille,height=taille,alpha=False)
    image.pixels.foreach_set(atlas.ravel())
    image.filepath_raw = str(chemin)
    image.file_format = "PNG"
    image.save()
    image.pack()
    return image


class Retouche(Architecture):
    def __init__(self):
        super().__init__()
        self.m["volet_patine"] = base.material("volet_patine","#647987")

    def volet(self,x=.43,y=-.10,z=.98,cote=-1):
        obj = self.box("Volet patiné", (x,y,z), (.25,.072,.76), "volet_patine",.023)
        obj.rotation_euler.y = .06 if x>0 else -.04
        for dz in (-.22,.23):
            self.box("Traverse du volet", (x,y+cote*.042,z+dz), (.225,.031,.057), "bois_sombre",.008)

    def cote(self,fonction,point,angle):
        presents = set(bpy.context.scene.objects)
        pose = Matrix.Translation(Vector(point)) @ Matrix.Rotation(angle,4,"Z")
        fonction()
        for obj in set(bpy.context.scene.objects)-presents:
            obj.matrix_world = pose @ obj.matrix_world

    def maison(self,style):
        super().maison(style)
        if style=="A":
            self.cote(lambda:self.fenetre(0,-.025,1.22,True),(1.814,.34,0),math.pi/2)
            self.cote(lambda:self.fenetre(0,-.025,1.40),(-1.814,.39,0),-math.pi/2)
            for side in (-1,1):
                self.beam("Montant irrégulier", (side*1.825,-.83,.32),(side*1.825,-.72,2.39),.071,sides=5)
            self.box("Frise cheminée", (1.015,.57,3.94), (.60,.64,.082), "bois_sombre",.022)
        elif style=="B":
            self.cote(lambda:self.fenetre(0,-.02,1.33,True),(-2.325,.34,0),-math.pi/2)
            self.box("Dos de la lucarne", (-1.14,-.76,3.48), (.85,1.0,.91), "enduit",.065)
            self.toit(-1.14,-.78,(.61,.57),1.22,(3.93,3.91),4.44,False,tuiles=(4,4))
            self.box("Fenêtre de la lucarne", (-1.14,-1.29,3.61), (.46,.12,.47), "bois_sombre",.056)
            self.box("Verre de la lucarne", (-1.14,-1.36,3.61), (.32,.035,.34), "lumiere_chaude",.022)
            self.box("Croisillon de la lucarne", (-1.14,-1.385,3.61), (.043,.033,.34), "bois",.007)
        else:
            self.cote(lambda:self.fenetre(0,-.025,1.94),(1.747,-.15,0),math.pi/2)
            for x in (-1.18,.15):
                for y,z in [(-2.68,.92),(-2.17,1.24),(-1.65,1.51)]:
                    self.beam("Balustre", (x,y,z-.53),(x,y+.033,z),.043,sides=5)
            self.box("Assise latérale", (1.70,.06,.27), (.35,2.18,.72), "pierre",.095)
        x,y = {"A":(-.91,-1.55),"B":(1.16,-1.72),"C":(.13,-1.45)}[style]
        self.beam("Potence de lanterne", (x,y,2.01),(x,y-.34,1.94),.036,sides=5)
        self.box("Verre teinté de la lanterne", (x,y-.34,1.78), (.13,.15,.22), "lumiere_chaude",.017)
        for z in (1.65,1.91):
            self.box("Fer de lanterne", (x,y-.34,z), (.20,.21,.055), "bois_sombre",.020)

    def toit(self,x=0,y=0,ailes=(2.05,2.05),d=3.45,eaves=(2.53,2.53),
             ridge=3.89,bleu=False,tuiles=(7,10)):
        palette = ["ardoise","ardoise_claire","ardoise_sombre"] if bleu else ["terracotta","tuile_claire","tuile_sombre"]
        rangs,colonnes = tuiles
        for side,span,rive in zip((-1,1),ailes,eaves):
            def point(u,v,dz=0):
                return (x+side*u*span,y+v*d*.5,
                        ridge-(ridge-rive)*u**.76+.055*math.sin(v*3+u*2+side)+.07*u**6+dz)

            sommets,faces,couleurs = [],[],[]
            for i in range(rangs):
                for j in range(colonnes):
                    u0,u1 = max(0,(i-.17)/rangs),(i+1)/rangs
                    decalage = (.033 if i%2==0 else -.035)
                    v0 = max(-1.02,-1+2*j/colonnes+decalage)
                    v1 = min(1.02,-1+2*(j+.99)/colonnes+decalage)
                    k = len(sommets)
                    sommets.extend([point(u0,v0,.029),point(u1,v0,.071),
                                    point(u1,v1,.071),point(u0,v1,.029),
                                    point(u1,v0,.013),point(u1,v1,.013)])
                    a,b = (k,k+1,k+2,k+3),(k+1,k+4,k+5,k+2)
                    faces.extend([a,b] if side>0 else [a[::-1],b[::-1]])
                    couleurs.extend([self.rng.choices(range(3),(8,2,2))[0],2])
            self.mesh("Tuiles patinées",sommets,faces,palette,couleurs)
            fond = [point(u,v) for u in (0,.25,.5,.75,1) for v in (-1.008,1.008)]
            quads = [(i,i+2,i+3,i+1) for i in range(0,8,2)]
            self.mesh("Volige",fond,[q if side>0 else q[::-1] for q in quads],[palette[2]])
            for v in (-1,1):
                for u0,u1 in ((0,.36),(.36,.69),(.69,1)):
                    self.beam("Rive",point(u0,v),point(u1,v),.053,sides=5)
        for j in range(7):
            self.box("Tuile faîtière", (x,y-d/2+(j+.5)*d/7,ridge+.075),
                     (.18,d/7+.04,.13), palette[2],.035)


def appliquer_atlas(obj,image):
    mesh = obj.data
    uv = mesh.uv_layers.active or mesh.uv_layers.new(name="Atlas")
    materiaux = [mat.name.split(".",1)[0] for mat in mesh.materials]
    for face in mesh.polygons:
        case = CASES[materiaux[face.material_index]]
        n = face.normal
        axe = max(range(3),key=lambda i:abs(n[i]))
        a,b = ((1,2),(0,2),(0,1))[axe]
        for boucle in face.loop_indices:
            p = obj.matrix_world @ mesh.vertices[mesh.loops[boucle].vertex_index].co
            u = .5 + math.atan(p[a]*.8)/math.pi
            v = .5 + math.atan((p[b]-1.1)*.73)/math.pi
            uv.data[boucle].uv = ((case%4+.07+.86*u)/4,(case//4+.07+.86*v)/4)
        face.material_index = 0
    mesh.materials.clear()
    mat = bpy.data.materials.new("Architecture atlas partagé")
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .86
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    mat.node_tree.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
    mesh.materials.append(mat)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    output = args.output.resolve()
    atlas = output/"materials"/"architecture_05B1R.png"
    source = output/"source"/"blender"/"buildings"
    dest = output/"models"/"buildings"
    noms = [f"BLD_Maison_{lettre}_05B1R" for lettre in "ABC"]
    cibles = [atlas]+[source/(nom+".blend") for nom in noms]+[dest/(nom+".glb") for nom in noms]
    if any(f.exists() for f in cibles):
        raise FileExistsError("Choisir un dossier de sortie neuf")
    for dossier in (atlas.parent,source,dest):
        dossier.mkdir(parents=True,exist_ok=True)
    for lettre,nom in zip("ABC",noms):
        debut = time.perf_counter()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = "METRIC"
        Retouche().maison(lettre)
        image = peindre_atlas(atlas)
        editable = [obj for obj in bpy.context.scene.objects if obj.type=="MESH"]
        applique = base.regrouper(editable,nom)
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        appliquer_atlas(applique,image)
        bpy.ops.wm.save_as_mainfile(filepath=str(source/(nom+".blend")))
        if bpy.ops.export_scene.gltf(filepath=str(dest/(nom+".glb")),export_format="GLB",export_yup=True) != {"FINISHED"}:
            raise RuntimeError(f"Export échoué pour {nom}")
        print(f"ARCHITECTURE {nom} {time.perf_counter()-debut:.3f} s")


if __name__ == "__main__":
    main()
