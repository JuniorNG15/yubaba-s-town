"""Reusable architecture for 05B.1. Run with Blender in background mode."""
import argparse
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).parent))
import produce_assets as base


class Architecture(base.Atelier):
    def __init__(self):
        super().__init__(52, "terracotta")
        for key, color in {
            "enduit": "#EAD5B4", "bois": "#805034", "pierre": "#929087",
            "terracotta": "#B95137", "tuile_claire": "#CF7858", "tuile_sombre": "#954431",
            "ardoise": "#397EAA", "ardoise_claire": "#5B94AC", "ardoise_sombre": "#33576F",
            "feuillage": "#788F45",
        }.items():
            self.m[key] = base.material(key, color)

    def fondation(self, x=0, y=0, w=3.75, d=2.9, h=.42, bas=-.20):
        self.box("Noyau maçonné", (x,y,bas+h/2), (w,d,h), "mortier", .07)
        for ligne in range(max(1, math.ceil(h/.29))):
            z = bas+min(h-.10,.14+ligne*.26)
            for cote in (-1,1):
                for i in range(max(2, round(w/.49))):
                    n = max(2, round(w/.49))
                    p = x+(i+.49)*w/n-w/2
                    self.gem("Moellon", (p,cote*d*.494+y,z), (w/n*.54,.12,.135),
                             "pierre" if (i+ligne)%4 else "mortier",1,.17)

    def panneau(self, x=0, y=0, w=3.6, d=2.8, bas=.28, haut=2.48):
        self.box("Enduit", (x,y,(bas+haut)/2), (w,d,haut-bas), "enduit", .07)
        for cote in (-1,1):
            facade = y+cote*(d/2+.012)
            for z in (bas+.09,haut-.08):
                self.box("Sablière", (x,facade,z), (w+.06,.13,.16), "bois", .018)
            for signe in (-1,1):
                p = x+signe*(w*.47)
                self.beam("Montant", (p,facade,bas), (p-signe*.055,facade,haut), .102,sides=5)
                self.beam("Aisselier", (p,facade,haut-.74), (p-signe*.49,facade,haut-.13), .062,sides=5)
            self.box("Lisse latérale", (x+cote*w/2,y,haut-.07), (.16,d,.16), "bois",.015)

    def toit(self, x=0, y=0, ailes=(2.05,2.05), d=3.45,
             eaves=(2.53,2.53), ridge=3.89, bleu=False):
        palette = (["ardoise","ardoise_claire","ardoise_sombre"] if bleu
                   else ["terracotta","tuile_claire","tuile_sombre"])
        for side, span, rive in zip((-1,1),ailes,eaves):
            def sommet(u,v):
                z = ridge-(ridge-rive)*u**.76 + .055*math.sin(v*3+u*2+side)
                z += .07*u**6
                return (x+side*u*span,y+v*d*.5,z)

            # Le fond opaque comble les joints. Le recouvrement est assemblé par surface.
            self.box("Panne", (x+side*span*.91,y,rive+.07), (.13,d,.15), "bois",.017)
            verts, faces, couleurs = [], [], []
            for ran in range(9):
                for col in range(12):
                    u0 = max(0,(ran-.20)/9)
                    u1 = (ran+1)/9
                    decalage = .045 if ran%2==0 else -.038
                    v0 = max(-1.02,-1+(col+decalage)/6)
                    v1 = min(1.02,-1+(col+.98+decalage)/6)
                    n = len(verts)
                    for u,v,levre in [(u0,v0,.04),(u1,v0,.086),(u1,v1,.087),(u0,v1,.04)]:
                        px,py,pz = sommet(u,v)
                        verts.append((px,py,pz+levre))
                    vb, vc = verts[n+1:n+3]
                    verts.extend([(vb[0],vb[1],vb[2]-.065),(vc[0],vc[1],vc[2]-.065)])
                    quad = (n,n+1,n+2,n+3)
                    bord = (n+1,n+4,n+5,n+2)
                    faces.extend([quad if side>0 else quad[::-1],bord if side>0 else bord[::-1]])
                    c = self.rng.choices(range(3),(7,2,2))[0]
                    couleurs.extend([c,2])
            fond = []
            for u in (0,.25,.5,.75,1):
                fond.extend([sommet(u,-1.005),sommet(u,1.005)])
            quads = [(i,i+2,i+3,i+1) for i in range(0,8,2)]
            self.mesh("Volige",fond,[f if side>0 else f[::-1] for f in quads],[palette[2]])
            self.mesh("Tuiles à recouvrement",verts,faces,palette,couleurs)
            for bout in (-1,1):
                for u,v in zip((0,.34,.67),(.34,.67,1)):
                    self.beam("Rive",sommet(u,bout),sommet(v,bout),.055,sides=5)
        for i in range(9):
            py = y-d/2+(i+.5)*d/9
            self.box("Faîtage", (x,py,ridge+.08), (.20,d/9+.045,.14), palette[2], .045)

    def pignons(self, x, y, w, d, sabliere, ridge, ailes, eaves):
        for cote in (-1,1):
            py = y+cote*d*.501
            marge = .01
            v = [(x-w/2,py,sabliere-.12),(x+w/2,py,sabliere-.12)]
            for i in range(15):
                dx = w/2-i*w/14
                side = int(dx>=0)
                z = ridge-(ridge-eaves[side])*(abs(dx)/ailes[side])**.76
                v.append((x+dx,py,z-marge))
            face = tuple(range(len(v)))
            self.mesh("Pignon d’enduit",v,[face if cote<0 else face[::-1]],["enduit"])
            self.beam("Poinçon", (x,py,sabliere-.16), (x,py,ridge-.16), .079,sides=5)

    def volet(self, x=.43, y=-.10, z=.98, cote=-1):
        self.box("Volet", (x,y,z), (.25,.072,.76), "ardoise",.023)
        for dy in (-.23,.23):
            self.box("Ferrure", (x,y+cote*.045,z+dy), (.24,.031,.042), "bois_sombre",0)

    def fenetre(self, x=0, y=-.1, z=1.05, coussin=False):
        self.window(x,y,z)
        cote = math.copysign(1,y)
        self.volet(x-.49,y+cote*.06,z,cote)
        self.volet(x+.49,y+cote*.06,z,cote)
        if coussin:
            self.jardiniere(x,y+cote*.21,z-.43)

    def porte(self, x=0, y=-.1, z=.0):
        self.box("Huisserie cintrée", (x,y,z+.95), (1.12,.20,1.90), "bois_sombre",.13)
        for i in range(5):
            p = i-2
            h = 1.72-.045*p*p
            self.box("Planche", (x+p*.177,y-.122,z+.08+h/2), (.172,.085,h), "bois",.025)
        self.gem("Loquet", (x+.25,y-.181,z+.94), (.049,.033,.052), "ocre",1)

    def cheminee(self, x=0, y=0, z=.8, h=1.30):
        self.box("Corps de cheminée", (x,y,z), (.55,.56,h), "pierre",.046)
        for i in range(4):
            self.box("Assise", (x+.07*(-1)**i,y-.286,z-.35+i*.21), (.36,.045,.074), "mortier",.012)
        self.box("Couronnement", (x,y,z+h/2), (.70,.69,.15), "mortier",.043)

    def auvent(self, x=0, y=-.3, z=2.02, w=1.47):
        for signe in (-1,1):
            self.beam("Console", (x+signe*w*.39,y+.29,z-.48),
                      (x+signe*w*.47,y-.48,z-.07), .053,sides=5)
        self.box("Auvent incliné", (x,y,z), (w,.93,.12), "terracotta",.045).rotation_euler.x = .25

    def jardiniere(self, x=0, y=0, z=.1):
        self.box("Bac", (x,y,z), (.82,.27,.20), "bois",.028)
        for i in range(5):
            self.gem("Feuille", (x-.29+i*.14,y,z+.13+self.rng.random()*.07),
                     (.11,.13,.16), "feuillage",1,.22)

    def escalier(self, x=0, y=0, haut=.64, n=4):
        for i in range(n):
            h = haut*(i+1)/n
            self.box("Marche", (x,y-(n-i-.50)*.30,h*.5), (1.22,.32,h), "pierre",.036)

    def maison(self, style):
        w,d,bas,haut,ailes,eaves,ridge,porte_x = {
            "A": (3.64,2.86,.30,2.44,(2.18,2.24),(2.60,2.57),4.02,-.19),
            "B": (4.65,3.20,.26,2.65,(2.95,2.48),(2.58,2.80),4.51,.48),
            "C": (3.50,2.65,.77,2.86,(2.05,2.27),(3.02,3.07),4.39,-.53),
        }[style]
        self.fondation(w=w+.14,d=d+.10,h=bas+.29)
        self.panneau(w=w,d=d,bas=bas,haut=haut)
        self.toit(ailes=ailes,d=d+.61,eaves=eaves,ridge=ridge,bleu=style=="C")
        self.pignons(0,0,w,d,haut,ridge,ailes,eaves)
        y = -d/2-.04
        self.porte(porte_x,y,bas-.06)
        self.escalier(porte_x,y-.12,bas,2 if style!="C" else 5)
        self.fenetre(w*.32 if style!="B" else -w*.30,y,bas+1.05,style!="B")
        self.fenetre(-w*.17,d/2+.04,bas+1.15)
        self.fenetre(w*.24,d/2+.04,bas+1.0,style=="B")
        self.box("Œil du pignon", (0,y-.06,haut+.45), (.32,.11,.41), "lumiere_chaude",.078)
        self.auvent(porte_x,y-.25,bas+1.93,1.62 if style=="B" else 1.37)
        self.cheminee(w*.28,.57,ridge-.38)
        if style=="B":
            self.panneau(2.64,.36,1.53,2.25,.25,1.97)
            self.fondation(2.64,.36,1.61,2.3,.50)
            self.toit(2.65,.36,(.94,1.03),2.65,(2.03,1.88),2.76,True)
            self.fenetre(2.67,-.80,1.23)
            for x in (-.26,1.19):
                self.beam("Potelet du porche", (x,y-.65,.25), (x+.04,y-.65,2.13),.061,sides=5)
        if style=="C":
            for x in (porte_x-.68,porte_x+.68):
                self.beam("Main courante", (x,y-1.63,.55), (x,y-.19,1.44),.065,sides=5)
                self.beam("Potelet", (x,y-1.59,.08), (x,y-1.59,.62),.051,sides=5)
        self.marker("Entrance",(porte_x,y-.15,bas))
        self.marker("Arrival",(porte_x,y-(1.86 if style=="C" else .95),0))


MODULES = {
    "Enduit_Colombages":"panneau", "Charpente":"charpente", "Soubassement":"fondation",
    "Toiture":"toit", "Porte":"porte", "Fenetre":"fenetre", "Volet":"volet",
    "Cheminee":"cheminee", "Auvent":"auvent", "Jardiniere":"jardiniere",
    "Escalier":"escalier", "Soutenement":"soutenement",
}


def construire(atelier, name):
    if name.startswith("Maison_"):
        atelier.maison(name[-1])
    elif name=="Charpente":
        atelier.beam("Faîtière", (0,-1.4,1.3), (0,1.4,1.3), .12,sides=5)
        for y in (-1.08,1.08):
            for side in (-1,1):
                atelier.beam("Chevron", (side*1.32,y,.12), (0,y,1.3), .095,sides=5)
    elif name=="Soutenement":
        atelier.fondation(w=2.4,d=.44,h=.79,bas=-.16)
        atelier.box("Chaperon", (0,0,.65), (2.46,.52,.17), "pierre",.039)
    else:
        getattr(atelier,MODULES[name])()


def produire(output, name):
    famille = "buildings" if name.startswith("Maison_") else "architecture"
    identifiant = ("BLD_" if famille=="buildings" else "MOD_")+name+"_05B1"
    source = output/"source"/"blender"/famille/(identifiant+".blend")
    modele = output/"models"/famille/(identifiant+".glb")
    if source.exists() or modele.exists():
        raise FileExistsError(f"Sortie déjà présente pour {identifiant}")
    source.parent.mkdir(parents=True, exist_ok=True)
    modele.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    construire(Architecture(),name)
    # La source garde les éléments éditables. Le modèle exporté partage une primitive par matériau.
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    meshes = [o for o in bpy.context.scene.objects if o.type=="MESH"]
    base.regrouper(meshes, identifiant)
    bpy.ops.object.material_slot_remove_unused()
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    if bpy.ops.export_scene.gltf(filepath=str(modele),export_format="GLB",export_yup=True) != {"FINISHED"}:
        raise RuntimeError(f"Export échoué pour {identifiant}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("elements",nargs="*")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    catalogue = [*MODULES,"Maison_A","Maison_B","Maison_C"]
    for name in args.elements or catalogue:
        if name not in catalogue:
            parser.error(f"Élément inconnu : {name}")
        produire(args.output.resolve(),name)


if __name__ == "__main__":
    main()
