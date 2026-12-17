import random
import math
import re
from itertools import combinations
from dataclasses import dataclass, field
from uuid import uuid4

LIEUX_PUBLICS = ["Marché", "École", "Atelier", "Dispensaire", "Puits"]
MAISON = "Maison"
MEMOIRE_MAX = 30

PROFILS = [
    # seuil = pression nécessaire pour rester chez soi (1.0 = ne reste jamais chez soi par prudence)
    dict(nom="Mara", role="soignante", quartier="haut", confiance=0.9, croyance_puits=0.2,
         croyance_contact=0.8, seuil=1.0, habituels=["Dispensaire", "Marché"]),
    dict(nom="Tomas", role="commerçant", quartier="bas", confiance=0.5, croyance_puits=0.5,
         croyance_contact=0.3, seuil=0.8, habituels=["Marché", "Puits"]),
    dict(nom="Ilse", role="parent", quartier="bas", confiance=0.6, croyance_puits=0.7,
         croyance_contact=0.5, seuil=0.3, habituels=["École", "Marché", "Puits"]),
    dict(nom="Bram", role="sceptique", quartier="bas", confiance=0.2, croyance_puits=0.3,
         croyance_contact=0.1, seuil=0.9, habituels=["Atelier", "Marché", "Puits"]),
    dict(nom="Noa", role="personne âgée", quartier="haut", confiance=0.8, croyance_puits=0.4,
         croyance_contact=0.6, seuil=0.2, habituels=["Marché", "Dispensaire", "Puits"]),
]


@dataclass
class Habitant:
    nom: str
    role: str
    quartier: str
    confiance: float          # confiance envers le dispensaire (0 à 1)
    croyance_puits: float     # croit que le puits est la source (0 à 1)
    croyance_contact: float   # croit à la transmission par contacts (0 à 1)
    seuil: float
    habituels: list
    etat: str = "S"           # S = sain, I = infecté, R = guéri
    lieu: str = MAISON
    memoire: list = field(default_factory=list)
    decision: dict = field(default_factory=dict)
    nouveaux: list = field(default_factory=list)

    id: str = ""
    risque_percu: float = 0.0
    historique_decisions: list = field(default_factory=list)
    archives: list = field(default_factory=list)
    duree_infection: int = 0  # tours exposes a la guerison ; conserve apres guerison

    def __post_init__(self):
        if not self.id:
            self.id = uuid4().hex

    def se_souvenir(self, tour, genre, detail, importance, **contexte):
        self.memoire.append({"tour": tour, "genre": genre, "detail": detail, "importance": importance,
                             **contexte})
        self.archives.append(dict(self.memoire[-1]))
        if importance >= 2:
            self.nouveaux.append(self.memoire[-1])
        if len(self.memoire) > MEMOIRE_MAX:
            # on oublie d'abord le moins important, et à égalité le plus ancien
            oubli = min(self.memoire, key=lambda m: (m["importance"], m["tour"]))
            self.memoire.remove(oubli)

    def retrouver_souvenirs(self, question, tour, limite=4):
        """Recherche locale dans les archives ; seules quelques entrées vont au prompt."""
        termes = {m for m in re.findall(r"\w+", question.casefold()) if len(m) > 3}
        accessibles = [m for m in self.archives if m["tour"] <= tour]
        def score(m):
            mots = set(re.findall(r"\w+", m["detail"].casefold()))
            return (len(termes & mots), m["importance"], m["tour"])
        return sorted(sorted(accessibles, key=score, reverse=True)[:limite], key=lambda m: m["tour"])


class MondeAgents:
    """Moteur commun. profils=None conserve les cinq profils historiques.

    infectes_initiaux accepte un nombre tiré sans remise (un par défaut)
    ou une liste de noms distincts. Une liste vide ne crée aucun infecté.
    Les ID explicites sont conservés ; sinon ils sont attribués dans l'ordre
    des profils, indépendamment des noms et du générateur sanitaire.
    """
    def __init__(self, beta=0.5, gamma=0.1, graine=42, delai_bulletin=2, avec_comportement=True,
                 profils=None, infectes_initiaux=1):
        for nom, valeur in (("beta", beta), ("gamma", gamma)):
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur) or not 0 <= valeur <= 1:
                raise ValueError(f"{nom} doit etre une probabilite finie entre 0 et 1")
        if type(delai_bulletin) is not int or delai_bulletin < 0:
            raise ValueError("delai_bulletin doit etre un entier positif ou nul")
        self.rng = random.Random(graine)
        self.beta = beta
        self.gamma = gamma
        self.delai_bulletin = delai_bulletin          # le dispensaire publie avec du retard
        self.avec_comportement = avec_comportement
        self.tour = 0
        profils = list(PROFILS if profils is None else profils)
        if not profils:
            raise ValueError("Il faut au moins un profil")
        ids_reserves = {p["id"] for p in profils if p.get("id")}
        self.habitants = []
        prochain_id = 1
        for p in profils:
            identifiant = p.get("id")
            if not identifiant:
                while f"habitant-{prochain_id}" in ids_reserves:
                    prochain_id += 1
                identifiant = f"habitant-{prochain_id}"
                ids_reserves.add(identifiant)
                prochain_id += 1
            self.habitants.append(Habitant(**dict(p, id=identifiant,
                                                 habituels=list(p["habituels"]))))
        if len({h.id for h in self.habitants}) != len(self.habitants) or len({h.nom for h in self.habitants}) != len(self.habitants):
            raise ValueError("Les identifiants et noms doivent etre uniques")
        for h in self.habitants:
            if not h.habituels or h.etat not in "SIR" or len(h.etat) != 1:
                raise ValueError("Profil : lieux habituels non vides et etat S, I ou R requis")
            for attr in ("confiance", "croyance_puits", "croyance_contact", "seuil"):
                v = getattr(h, attr)
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1:
                    raise ValueError(f"Profil : {attr} doit etre entre 0 et 1")
        if isinstance(infectes_initiaux, list):
            if any(not isinstance(nom, str) for nom in infectes_initiaux):
                raise ValueError("Les noms des infectés initiaux doivent être des chaînes")
            if len(set(infectes_initiaux)) != len(infectes_initiaux):
                raise ValueError("Les noms des infectés initiaux doivent être distincts")
            inconnus = set(infectes_initiaux) - {h.nom for h in self.habitants}
            if inconnus:
                raise ValueError(f"Noms d'infectés initiaux inconnus : {', '.join(sorted(inconnus))}")
            selection = [h for h in self.habitants if h.nom in infectes_initiaux]
        elif type(infectes_initiaux) is int and 0 <= infectes_initiaux <= len(self.habitants):
            selection = [self.rng.choice(self.habitants)] if infectes_initiaux == 1 else self.rng.sample(self.habitants, infectes_initiaux)
        else:
            raise ValueError("infectes_initiaux doit être un entier entre 0 et la population ou une liste de noms")
        for h in self.habitants:
            h.etat, h.duree_infection = "S", 0
        # Conserver le tirage historique dans le cas par defaut.
        for h in selection:
            h.etat = "I"
        self.historique_infectes = [len(selection)]
        self.dernier_bulletin = 0

    def compter(self):
        return {e: sum(1 for h in self.habitants if h.etat == e) for e in "SIR"}

    def evenements_init(self):
        return [{"tour": 0, "habitant": h.nom, "type": "init", "lieu": h.lieu, "etat": h.etat,
                 "role": h.role, "quartier": h.quartier, "id": h.id} for h in self.habitants]

    def bulletin(self):
        i = self.tour - self.delai_bulletin
        return self.historique_infectes[i] if i >= 0 else 0

    def _changer(self, evts, T, h, cible, nouvelle):
        attr = "croyance_" + cible
        ancienne = getattr(h, attr)
        nouvelle = max(0.0, min(1.0, nouvelle))
        if nouvelle != ancienne:
            setattr(h, attr, nouvelle)
            evts.append({"tour": T, "habitant": h.nom, "type": "croyance",
                         "cible": cible, "valeur": nouvelle})

    def _decider(self, h, risque, a_vu_malade):
        h.risque_percu = min(1.0, h.confiance * h.croyance_contact * risque + (0.4 if a_vu_malade else 0.0))
        lieux = list(h.habituels)
        if not self.avec_comportement:
            return self.rng.choice(lieux), "R0_habitude", "va dans un de ses lieux habituels"
        if h.etat == "I" and self.rng.random() < 0.6:
            return MAISON, "R1_malade", "symptômes : reste à la maison"
        pression = h.risque_percu
        if pression > h.seuil:
            return MAISON, "R2_prudence", f"pression {pression:.2f} > seuil {h.seuil:.2f}"
        objectif = self._objectif_lieu(h, lieux, pression)
        if objectif is not None:
            return objectif
        if h.croyance_puits > 0.5 and "Puits" in lieux and len(lieux) > 1:
            lieux.remove("Puits")
            return self.rng.choice(lieux), "R3_evite_puits", f"croit le puits contaminé ({h.croyance_puits:.2f})"
        return self.rng.choice(lieux), "R0_habitude", "va dans un de ses lieux habituels"

    def _objectif_lieu(self, h, lieux, pression):
        return None

    def _contacts(self, T, evts):
        """Une arete par paire co-presente, hors maisons (foyers distincts)."""
        contacts = []
        for a, b in combinations(self.habitants, 2):
            if a.lieu == b.lieu and a.lieu != MAISON:
                contact = {"tour": T, "type": "contact", "habitant": a.nom,
                           "avec": b.nom, "ids": [a.id, b.id], "lieu": a.lieu}
                contacts.append(contact)
        evts.extend(contacts)
        return contacts

    def _sante(self, T, evts):
        """Transmission sur les contacts initiaux ; guerison geometrique inchangee.

        Un nouvel infecte commence a zero ; chaque tour suivant passe infecte
        ajoute un tour, y compris le tour de guerison. Pas de cascade sanitaire.
        """
        contacts = self._contacts(T, evts)
        par_id = {h.id: h for h in self.habitants}
        sources = {}
        for contact in contacts:
            a, b = (par_id[i] for i in contact["ids"])
            for cible, source in ((a, b), (b, a)):
                if cible.etat == "S" and source.etat == "I":
                    sources.setdefault(cible.id, []).append(source)
        nouveaux = []
        for h in self.habitants:
            exposes = sources.get(h.id, [])
            if exposes:
                tirage = self.rng.random()
                if tirage < 1 - (1 - self.beta) ** len(exposes):
                    # Partition du meme tirage en premiers contacts reussis :
                    # aucune consommation aleatoire supplementaire pour la trace.
                    cumul = 0.0
                    for i, source in enumerate(exposes):
                        cumul += self.beta * (1 - self.beta) ** i
                        if tirage < cumul:
                            break
                    nouveaux.append((h, source))
        for h in self.habitants:
            if h.etat == "I":
                h.duree_infection += 1
                if self.rng.random() < self.gamma:
                    h.etat = "R"
                    evts.append({"tour": T, "habitant": h.nom, "type": "guerison",
                                 "lieu": h.lieu, "duree_infection": h.duree_infection})
        for h, source in nouveaux:
            h.etat, h.duree_infection = "I", 0
            candidats = sources[h.id]
            evts.append({"tour": T, "habitant": h.nom, "type": "contamination", "lieu": h.lieu,
                         "source": source.nom, "source_id": source.id,
                         "sources_contact": [x.id for x in candidats]})

    def avancer(self):
        T = self.tour + 1
        evts = []
        bulletin = self.bulletin()
        risque = min(1.0, 2.0 * bulletin / len(self.habitants))
        bulletin_nouveau = bulletin != self.dernier_bulletin
        self.dernier_bulletin = bulletin

        # 1. Le bulletin du dispensaire renforce la croyance « contacts », selon la confiance
        if self.avec_comportement and bulletin > 0:
            for h in self.habitants:
                self._changer(evts, T, h, "contact",
                              h.croyance_contact + 0.1 * h.confiance * (1 - h.croyance_contact))
                if bulletin_nouveau:
                    h.se_souvenir(T, "bulletin", f"le dispensaire déclare {bulletin} cas", 2)

        # 2. Décisions (agents à règles) et déplacements
        for h in self.habitants:
            a_vu = any(m["genre"] == "vu_malade" and m["tour"] >= self.tour - 1 for m in h.memoire)
            h.risque_percu = min(1.0, h.confiance * h.croyance_contact * risque + (0.4 if a_vu else 0.0))
            choix, regle, detail = self._decider(h, risque, a_vu)
            h.decision = {"tour": T, "choix": choix, "regle": regle, "detail": detail,
                          "risque_percu": h.risque_percu}
            h.historique_decisions.append(dict(h.decision))
            evts.append({"tour": T, "habitant": h.nom, "type": "decision",
                         "choix": choix, "regle": regle, "detail": detail})
            if choix != h.lieu:
                evts.append({"tour": T, "habitant": h.nom, "type": "deplacement", "de": h.lieu, "vers": choix})
                h.lieu = choix

        # 3. Rencontres dans les lieux publics : observations et rumeur du puits
        presents = {}
        for h in self.habitants:
            if h.lieu != MAISON:
                presents.setdefault(h.lieu, []).append(h)
        croyances = {h.id: h.croyance_puits for h in self.habitants}
        for lieu, groupe in presents.items():
            for h in groupe:
                autres = [x for x in groupe if x is not h]
                if not autres:
                    continue
                malade = next((x for x in autres if x.etat == "I"), None)
                if malade:
                    h.se_souvenir(T, "vu_malade", f"{malade.nom} semble malade ({lieu})", 2)
                if self.avec_comportement:
                    parleur = self.rng.choice(autres)
                    avant = h.croyance_puits
                    nouvelle = h.croyance_puits + 0.3 * (croyances[parleur.id] - h.croyance_puits) * (1 - 0.5 * h.confiance)
                    self._changer(evts, T, h, "puits", nouvelle)
                    h.se_souvenir(T, "conversation", f"a parlé avec {parleur.nom} ({lieu})", 1)
                    evts.append({"tour": T, "habitant": h.nom, "type": "conversation", "avec": parleur.nom,
                                 "lieu": lieu, "sujet": "puits", "avant": round(avant, 2),
                                 "apres": round(h.croyance_puits, 2)})

        # 4. Santé : contamination dans les lieux publics seulement, puis guérisons
        self._sante(T, evts)

        for h in self.habitants:
            for m in h.nouveaux:
                evts.append({"tour": T, "habitant": h.nom, "type": "souvenir", "genre": m["genre"], "detail": m["detail"]})
            h.nouveaux.clear()
        self.tour = T
        self.historique_infectes.append(self.compter()["I"])
        return evts
