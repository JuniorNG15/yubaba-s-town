"""Raccord du modèle sanitaire adapté au moteur direct de Godot."""

import math
import random
from collections import Counter, defaultdict
from contextlib import contextmanager

from monde import MAISON
from temps import MondeTemporel
from simulation.core.etat_agent import EtatAgent, EtatSante, Phenotype

SYMPTOMES_VISIBLES = {
    Phenotype.TOUX_FIEVRE: "toux et signes de fièvre",
    Phenotype.BOUTONS_ERUPTION: "boutons et éruption cutanée",
    Phenotype.GRAVE_DETRESSE: "difficulté à respirer",
}


class MondeSanitaire(MondeTemporel):
    SEUIL_ETAL = 0.4
    AFFECTATIONS_SOCIALES = True

    def __init__(self, objectif_tomas=False, **config):
        super().__init__(**config)
        self.objectif_tomas = objectif_tomas
        self.rng_sante = random.Random(config.get("graine", 42) + 22019)
        self.sante = {h.id: EtatAgent() for h in self.habitants}
        for h in self.habitants:
            if h.etat == "I":
                self._infecter(h)
                etat = self.sante[h.id]
                etat.etat = (EtatSante.INFECTIEUX_ASYMPTOMATIQUE
                             if etat.phenotype == Phenotype.ASYMPTOMATIQUE
                             else EtatSante.INFECTIEUX_SYMPTOMATIQUE)
        self.historique_detectes = [0]

    def _infecter(self, h):
        rng = self.rng_sante
        phenotype = rng.choice(list(Phenotype))
        incubation = rng.randint(2, 5)
        detection = rng.randint(1, 3)
        tirage = rng.random()
        duree = (math.inf if self.gamma == 0 else 1 if self.gamma == 1 else
                 1 + math.floor(math.log1p(-tirage) / math.log1p(-self.gamma)))
        self.sante[h.id].infection(phenotype, incubation, duree, detection, rng.getrandbits(32))
        h.etat = "I"

    def etat_detaille(self, h):
        etat = self.sante[h.id]
        return {"etat_sanitaire": etat.etat.value,
                "phenotype": etat.phenotype.value if etat.est_visible() and etat.etat in (
                    EtatSante.INFECTIEUX_SYMPTOMATIQUE, EtatSante.DETECTE_ISOLE) else None}

    def compte_sanitaire(self):
        comptes = Counter(etat.etat.value for etat in self.sante.values())
        return {etat.value: comptes[etat.value] for etat in EtatSante}

    def bulletin(self):
        index = self.tour - self.delai_bulletin
        return self.historique_detectes[index] if index >= 0 else 0

    @contextmanager
    def _symptomes_visibles(self, habitants):
        masques = [h for h in habitants if h.etat == "I"
                   and self.sante[h.id].etat != EtatSante.INFECTIEUX_SYMPTOMATIQUE]
        for h in masques:
            h.etat = "S"
        try:
            yield
        finally:
            for h in masques:
                h.etat = "I"

    def _decider(self, h, risque, a_vu_malade):
        if self.sante[h.id].isole:
            if self.social and (trace := self.social.traces.get(h.id)):
                self._liens_sociaux[h.id] = dict(
                    discussion_id=trace["discussion_id"], causal=False, choix=MAISON,
                    justification="cas détecté et isolé", regle="R5_isolement",
                    motif="L’isolement impose le retour à la maison.")
            return MAISON, "R5_isolement", "cas détecté et isolé"
        with self._symptomes_visibles((h,)):
            return super()._decider(h, risque, a_vu_malade)

    def _objectif_lieu(self, h, lieux, pression):
        if not self.objectif_tomas or h.nom != "Tomas" or "Marché" not in lieux:
            return None
        if pression >= self.SEUIL_ETAL:
            return MAISON, "R2_prudence", (
                f"Reporte l’ouverture de l’étal : risque {pression:.2f} ≥ seuil de l’étal {self.SEUIL_ETAL:.2f}.")
        if h.lieu != "Marché":
            return "Marché", "R6_tenir_etal", (
                f"Va tenir son étal : risque {pression:.2f} < seuil de l’étal {self.SEUIL_ETAL:.2f}.")
        return None

    def metadonnees_decision(self, h):
        meta = super().metadonnees_decision(h)
        if self.objectif_tomas and h.nom == "Tomas" and h.decision:
            meta["objectif_role"] = dict(nom="Tenir son étal", risque=h.risque_percu,
                                         seuil=self.SEUIL_ETAL,
                                         marche_ouvert="Marché" not in self.lieux_fermes)
        return meta

    def _conversations(self, T, evts):
        with self._symptomes_visibles(self.habitants):
            super()._conversations(T, evts)

    def _observer_malade(self, T, h, malade, lieu):
        if not self.social:
            return super()._observer_malade(T, h, malade, lieu)
        symptome = SYMPTOMES_VISIBLES[self.sante[malade.id].phenotype]
        observation = dict(provenance=f"symptomes:{T}:{malade.id}:{lieu}",
                           habitant_observe_id=malade.id, lieu=lieu, symptome=symptome)
        h.se_souvenir(T, "vu_malade", f"{malade.nom} semble malade ({lieu}) : {symptome}",
                     2, observation=observation)

    def _information_officielle(self, T, evts, bulletin, nouveau):
        if self.social:
            oubli = self.p["oubli"]
            for h in self.habitants:
                trace = self.social.traces.get(h.id)
                if trace:
                    prior = self.prior[h.nom][0 if trace["sujet"] == "puits" else 1]
                    trace["avec_information"] = trace["apres"] + oubli * (prior - trace["apres"])
                    trace["sans_information"] = trace["avant"] + oubli * (prior - trace["avant"])
                    trace["informations_communes"] = 0
        super()._information_officielle(T, evts, bulletin, nouveau)

    def _assimiler_information(self, T, evts, h, cible, valeur, poids):
        trace = self.social.traces.get(h.id) if self.social else None
        if trace and trace["sujet"] == cible and "avec_information" in trace:
            for cle in ("avec_information", "sans_information"):
                avant = trace[cle]
                trace[cle] = max(0.0, min(1.0, avant + poids * (valeur - avant)))
            trace["informations_communes"] += 1
        super()._assimiler_information(T, evts, h, cible, valeur, poids)

    def _sante(self, T, evts):
        contacts = self._contacts(T, evts)
        habitants = {h.id: h for h in self.habitants}
        sources = defaultdict(list)
        for contact in contacts:
            a, b = contact["ids"]
            for cible, source in ((a, b), (b, a)):
                if self.sante[cible].etat == EtatSante.SAIN and self.sante[source].peut_contaminer():
                    sources[cible].append(source)
        expositions = {}
        for cible, candidats in sources.items():
            for source in candidats:
                if self.rng_sante.random() < self.beta:
                    expositions[cible] = source
                    break

        for h in self.habitants:
            etat = self.sante[h.id]
            avant = etat.etat
            if avant != EtatSante.DETECTE_ISOLE or (
                    not etat.est_grave() and self.rng_sante.random() < self.gamma):
                etat.avancer_tour(self.rng_sante)
            if etat.peut_etre_detecte() or (
                    avant != EtatSante.DETECTE_ISOLE and etat.etat == EtatSante.DETECTE_ISOLE):
                etat.etat = EtatSante.DETECTE_ISOLE
                etat.tours_dans_etat = 0
                etat.detecte = etat.isole = True
            if etat.etat == EtatSante.GUERI:
                etat.isole = False
            if h.id in expositions:
                source = expositions[h.id]
                self._infecter(h)
                evts.append(dict(tour=T, habitant=h.nom, type="contamination", lieu=h.lieu,
                                 source=habitants[source].nom, source_id=source,
                                 sources_contact=sources[h.id]))
            if avant != etat.etat:
                if etat.etat == EtatSante.GUERI:
                    h.etat = "R"
                    evts.append(dict(tour=T, habitant=h.nom, type="guerison", lieu=h.lieu))
                evts.append(dict(tour=T, habitant=h.nom, type="etat_sanitaire", lieu=h.lieu,
                                 etat_avant=avant.value, **self.etat_detaille(h)))
        self.historique_detectes.append(sum(etat.isole for etat in self.sante.values()))
