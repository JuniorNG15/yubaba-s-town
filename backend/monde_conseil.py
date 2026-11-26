from monde import MAISON
from monde_info import MondeInfo

# Politique du conseil : hypothèses de modélisation, à discuter et à justifier.
PARAMS_CONSEIL = {
    "mesures": ("Marché",),     # lieux que le conseil peut fermer
    "seuil_fermeture": 2,       # nombre de cas déclarés (bulletin, avec son retard) qui déclenche la fermeture
    "seuil_reouverture": 0,     # nombre de cas déclarés en dessous duquel on peut rouvrir
    "duree_min": 5,             # durée minimale d'une fermeture, en tours
    "effet_annonce": 0.10,      # une fermeture annoncée renforce la croyance « contacts » (selon la confiance)
}

ACTIVITES_PAR_ROLE = {"commerçant": "Marché", "ouvrier": "Atelier"}


class MondeConseil(MondeInfo):
    """MondeInfo + un conseil de la ville qui prend des décisions sanitaires (fermer ou rouvrir des lieux).
    Trois mécanismes restent séparés : règles sanitaires (_sante), décisions individuelles (_decider),
    propagation de l'information (_conversations, _information_officielle) ; le conseil est un quatrième acteur."""

    def __init__(self, conseil=None, economie_fermetures=False, **kw):
        if type(economie_fermetures) is not bool:
            raise ValueError("economie_fermetures doit être un booléen")
        super().__init__(**kw)
        self.c = dict(PARAMS_CONSEIL, **(conseil or {}))
        self.lieux_fermes = {}          # lieu -> tour de la fermeture
        self.forces_maison = 0          # habitants dont tous les lieux habituels étaient fermés
        self.economie_fermetures = economie_fermetures
        self.manque_a_gagner = {}

    def _information_officielle(self, T, evts, bulletin, nouveau):
        super()._information_officielle(T, evts, bulletin, nouveau)
        self._conseil(T, evts, bulletin)
        if self.economie_fermetures and self.lieux_fermes:
            for h in self.habitants:
                lieu = ACTIVITES_PAR_ROLE.get(h.role)
                if lieu not in self.lieux_fermes:
                    continue
                cumul = self.manque_a_gagner.get(h.id, 0) + 1
                self.manque_a_gagner[h.id] = cumul
                evts.append(dict(tour=T, habitant=h.nom, agent_id=h.id,
                                 type="manque_a_gagner", lieu=lieu, perte=1, cumul=cumul))

    def _conseil(self, T, evts, bulletin):
        for lieu in self.c["mesures"]:
            if lieu not in self.lieux_fermes and bulletin >= self.c["seuil_fermeture"]:
                self.lieux_fermes[lieu] = T
                self._annoncer(T, evts, "fermeture", lieu, bulletin)
            elif (lieu in self.lieux_fermes and T - self.lieux_fermes[lieu] >= self.c["duree_min"]
                  and bulletin <= self.c["seuil_reouverture"]):
                del self.lieux_fermes[lieu]
                self._annoncer(T, evts, "reouverture", lieu, bulletin)

    def _annoncer(self, T, evts, action, lieu, bulletin):
        evts.append({"tour": T, "habitant": "Conseil", "type": "mesure", "action": action, "lieu": lieu,
                     "motif": f"{bulletin} cas déclarés"})
        for h in self.habitants:
            h.se_souvenir(T, "mesure", f"le conseil annonce : {action} du lieu {lieu}", 3)
            if action == "fermeture":
                self._changer(evts, T, h, "contact",
                              h.croyance_contact + self.c["effet_annonce"] * h.confiance * (1 - h.croyance_contact))

    def _decider(self, h, risque, a_vu_malade):
        if not self.lieux_fermes:
            return super()._decider(h, risque, a_vu_malade)
        ouverts = [l for l in h.habituels if l not in self.lieux_fermes]
        if not ouverts:
            self.forces_maison += 1
            return MAISON, "R4_ferme", "tous ses lieux habituels sont fermés"
        if len(ouverts) == len(h.habituels):
            return super()._decider(h, risque, a_vu_malade)
        original = h.habituels
        h.habituels = ouverts
        try:
            return super()._decider(h, risque, a_vu_malade)
        finally:
            h.habituels = original
