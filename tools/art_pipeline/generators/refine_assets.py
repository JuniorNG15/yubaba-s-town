"""Procedural second pass, preserving the V1 source and export pipeline."""
import argparse
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import produce_assets as base
import bpy


ANIMER_V1 = base.animer_mara


def animer(mesh):
    ANIMER_V1(mesh)
    rig = mesh.parent
    donnees = rig.animation_data
    piste = donnees.nla_tracks["Walk"]
    action = piste.strips[0].action
    for track in donnees.nla_tracks:
        track.mute = True
    donnees.action = action
    for image in (1, 7, 13, 19, 25):
        phase = math.tau*(image-1)/24
        racine = rig.pose.bones["Racine"]
        racine.location.z = 0.0
        racine.location.y = -.022*abs(math.cos(phase))
        racine.keyframe_insert(data_path="location", frame=image, group="Racine")
        for cote, offset in ((".L", 0), (".R", math.pi)):
            angle = phase+offset
            for os, flexion in (("Cuisse", .29*math.cos(angle)),
                                ("Tibia", -.06-.39*max(0, math.sin(angle))),
                                ("Bras", -.18*math.cos(angle)),
                                ("AvantBras", -.12-.07*math.sin(angle))):
                bone = rig.pose.bones[os+cote]
                bone.rotation_euler.x = flexion
                bone.keyframe_insert(data_path="rotation_euler", frame=image, group=bone.name)
    donnees.action = None
    for track in donnees.nla_tracks:
        track.mute = False
    bpy.context.scene.frame_set(1)


class Atelier(base.Atelier):
    def __init__(self, seed, toiture):
        super().__init__(seed, toiture)
        for name, color in {"tuile_claire": "#C96945", "tuile_moyenne": "#A14734", "iris": "#765136",
                            "cuir": "#65422E", "lèvre": "#9C493B", "pierre_claire": "#ABA08B"}.items():
            self.m[name] = base.material(name, color)

    def roof(self, name, span, rise, eaves, length, mat, cloth=False):
        super().roof(name, span, rise, eaves, length, mat, cloth)
        if cloth:
            for side in (-1, 1):
                verts, faces, colors = [], [], []
                for i in range(37):
                    u = i / 18 - 1
                    z = eaves + rise * (1 - abs(u))**.83 + .06*math.sin(3*side+u)
                    verts.extend(((u*span, side*length, z), (u*span, side*(length+.06), z-.14-.075*math.sin(i*math.pi/6)**2)))
                    if i:
                        j = 2*i
                        faces.append((j-2,j-1,j+1,j) if side > 0 else (j,j+1,j-1,j-2))
                        colors.append(((i-1)//6)%2)
                self.mesh("Retombée festonnée", verts, faces, ["tissu","terracotta"], colors)
            return
        if name != "Tuiles continues":
            return
        verts, faces, colors = [], [], []
        for side in (-1, 1):
            for row in range(9):
                for col in range(11):
                    u = (row+.45)/9
                    v = (col+.5+.18*(row%2))/11*2-1
                    if v >= .98:
                        continue
                    j = len(verts)
                    color = self.rng.choices(range(3), weights=(5,2,2))[0]
                    for depth in (0,.046+self.rng.uniform(0,.015)):
                        for du,dv in ((-.063,-.088),(.056,-.082),(.066,.074),(-.057,.086)):
                            uu = max(0, u + du)
                            vv = min(1.015, v + dv)
                            z = eaves + rise*(1-uu**.8) + .06*math.sin(3*vv+side*uu)
                            verts.append((side*uu*span,vv*length,z+.042+depth))
                    quads = [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
                    for face in quads:
                        faces.append(tuple(j+i for i in (face if side < 0 else face[::-1])))
                        colors.append(color)
        self.mesh("Tuiles à recouvrement", verts, faces, ["terracotta","tuile_claire","tuile_moyenne"], colors)

    def house(self):
        super().house()
        for side in (-1,1):
            x = side*1.85
            self.box("Retrait latéral", (x,-.12,1.52), (.13,.8,.77), "bois_sombre", .05)
            self.box("Verre latéral", (x+side*.072,-.12,1.52), (.037,.52,.47), "lumiere_chaude")
            self.box("Croisée latérale", (x+side*.10,-.12,1.52), (.052,.068,.49), "bois")
            for y in (-.68,.43):
                self.box("Volet", (x+side*.09,y,1.52), (.09,.25,.68), "ardoise", .028)
            self.beam("Écharpe", (x,.72,.6),(x,1.33,1.33), .07)
        for i in range(4):
            self.box("Assise de cheminée", (.79,.59,3.12+.16*i), (.50,.56,.124),
                     "pierre_claire" if i%3==0 else "pierre", .03)
        for row in range(2):
            for i in range(4-row):
                x = -.9+i*.19+row*.085
                self.beam("Bûche", (x,1.46,.15+row*.15),(x,1.91,.17+row*.15), .085,"bois_clair")
        self.box("Lanterne murale", (.62,-1.64,1.89), (.17,.16,.22), "lumiere_chaude", .04)
        self.box("Capot de lanterne", (.62,-1.64,2.02), (.21,.20,.065), "bois_sombre")

    def market(self):
        super().market()
        for sign in (-1,1):
            self.beam("Cheville", (sign*2.02,-1.34,2.48),(sign*2.03,-1.11,2.50),.035,"bois_clair")
            for i in range(3):
                x = sign*(1.17+.12*i)
                self.beam("Herbe suspendue", (x,1.13,2.51),(x+.06,1.11,2.20-.04*i),.026,"sous_bois", sides=5)
                self.gem("Bractée", (x+.061,1.11,2.24-.04*i),(.075,.055,.12),"feuillage",1,.13)
        for i, x in enumerate((-.48,.18,.63)):
            self.gem("Sac de graines", (x,.54,.34),(.23,.19,.33),"tissu" if i%2==0 else "ocre",2,.09)
            self.beam("Lien", (x,.54,.58),(x+.03,.54,.66),.06,"bois_sombre")
        self.crate((1.55,.55,.01))
        self.box("Lanterne suspendue", (-1.52,-1.30,2.12),(.20,.19,.29),"lumiere_chaude",.04)
        self.beam("Suspente",(-1.52,-1.30,2.26),(-1.52,-1.30,2.52),.025,"bois_sombre")
        for x in (-.84,-.68,.53,.73):
            self.gem("Courge", (x,-.44,1.13),(.13,.11,.096),"fruit",2,.14)

    def loft(self, name, rings, palette, detail=16, bands=None):
        vertices, faces, colors = [], [], []
        for z,x,y,rx,ry in rings:
            for i in range(detail):
                a = math.tau*i/detail
                vertices.append((x+rx*math.cos(a),y+ry*math.sin(a),z))
        faces.append(tuple(range(detail-1,-1,-1)))
        colors.append(0)
        for row in range(len(rings)-1):
            for i in range(detail):
                j = row*detail+i
                k = row*detail+(i+1)%detail
                faces.append((j,k,k+detail,j+detail))
                colors.append(bands[row] if bands else 0)
        start = (len(rings)-1)*detail
        faces.append(tuple(range(start,start+detail)))
        colors.append(len(palette)-1)
        obj = self.mesh(name, vertices, faces, palette, colors)
        for face in obj.data.polygons:
            face.use_smooth = True
        return obj

    def mara(self):
        self.loft("Tunique",[(.81,0,0,.24,.16),(.88,0,0,.27,.19),(1.04,0,0,.235,.175),
                            (1.20,0,0,.24,.18),(1.30,0,0,.293,.165),(1.36,0,0,.21,.132),(1.40,0,0,.11,.104)],["sauge"])
        head = self.loft("Tête",[(1.38,0,.004,.091,.092),(1.47,0,-.018,.136,.132),(1.51,0,-.032,.192,.169),
                               (1.59,0,-.025,.235,.186),(1.70,0,-.012,.24,.201),(1.80,0,.005,.203,.183),
                               (1.88,0,.04,.123,.129),(1.912,0,.048,.038,.043)],["peau"],24)
        # Keep the head assignment compatible with the V1 weighting routine.
        head.location.z = 1.62
        for v in head.data.vertices:
            v.co.z -= 1.62
        for s in (-1,1):
            self.loft("Manche",[(.848,s*.363,-.04,.027,.027),(.883,s*.369,-.031,.050,.044),
                       (.94,s*.364,-.012,.049,.05),(1.0,s*.352,.002,.057,.058),
                       (1.095,s*.328,.009,.066,.069),(1.15,s*.316,.009,.097,.086),
                       (1.24,s*.292,.007,.112,.104),(1.33,s*.263,.003,.102,.091),(1.365,s*.24,0,.056,.058)],
                       ["peau","sauge"],16,[0,0,0,0,0,1,1,1])
            self.loft("Jambe",[(.116,s*.12,0,.066,.074),(.22,s*.12,.02,.082,.084),
                       (.40,s*.12,.018,.096,.100),(.505,s*.119,-.016,.104,.103),
                       (.61,s*.116,.014,.119,.121),(.74,s*.117,.019,.126,.125),(.91,s*.116,0,.112,.105)],["sous_bois"])
            self.loft("Chaussure",[(.004,s*.12,-.056,.100,.158),(.044,s*.12,-.059,.113,.174),
                                   (.092,s*.12,-.055,.113,.163),(.166,s*.12,.012,.076,.085)],["cuir"])
            self.gem("Oreille",(s*.228,.001,1.592),(.046,.044,.065),"peau",2)
            self.gem("Orbites",(s*.088,-.181,1.678),(.066,.049,.043),"peau",2)
            self.gem("Blanc de l’œil",(s*.088,-.221,1.676),(.051,.025,.031),"tissu",2)
            self.gem("Iris",(s*.088,-.240,1.674),(.028,.016,.026),"iris",2)
            self.gem("Pupille",(s*.089,-.253,1.674),(.015,.007,.017),"encre",2)
            self.gem("Reflet",(s*.089-.009,-.260,1.686),(.009,.004,.008),"tissu",1)
            self.beam("Sourcil",(s*.130,-.214,1.738),(s*.048,-.217,1.751),.014,"bois_sombre",sides=6)
            for i in range(4):
                a = s*(.38+i*.26)
                self.beam("Mèche",(.19*math.sin(a),.095,1.89),
                          (.237*math.sin(a),-.12+.029*i,1.82-.032*i),.049,"bois_sombre",top=.62)
        coiffure = self.loft("Coiffe",[(1.62,0,.115,.17,.10),(1.75,0,.052,.247,.191),
                                  (1.86,0,.037,.220,.173),(1.93,0,.062,.133,.114),(1.949,0,.073,.05,.052)],["bois_sombre"],20)
        coiffure.location.z = 1.75
        for v in coiffure.data.vertices:
            v.co.z -= 1.75
        self.gem("Nez",(0,-.207,1.622),(.044,.060,.060),"peau",3)
        self.beam("Sourire",(-.036,-.198,1.566),(0,-.211,1.553),.011,"lèvre",sides=6)
        self.beam("Sourire",(0,-.211,1.553),(.041,-.199,1.566),.011,"lèvre",sides=6)
        self.loft("Tablier",[(.79,0,-.14,.184,.048),(.90,0,-.145,.208,.067),(1.04,0,-.158,.183,.053),(1.22,0,-.145,.148,.049)],["enduit"])
        for a,b in [((-.20,-.106,1.34),(-.09,-.195,1.22)),((-.09,-.195,1.22),(.10,-.202,1.04)),((.10,-.202,1.04),(.22,-.169,.89))]:
            self.beam("Bandoulière",a,b,.022,"cuir",sides=6)
        self.box("Sacoche",(.228,-.17,.88),(.28,.17,.27),"cuir",.057)
        self.box("Rabat",(.228,-.25,.923),(.25,.045,.126),"bois_clair",.031)
        self.gem("Fermoir",(.228,-.28,.903),(.026,.013,.026),"ocre",1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=base.ROOT/"assets")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    base.Atelier = Atelier
    base.animer_mara = animer
    for ident in ("BLD_House", "BLD_Market", "CHR_Mara"):
        base.CATALOGUE[ident+"_02"] = base.CATALOGUE[ident+"_01"]
        base.produire(ident+"_02", args.seed, args.output.resolve(), "terracotta")


if __name__ == "__main__":
    main()
