"""Routage expérimental Laya et appels Ollama sur le moteur direct."""

import os
import time

import llm
from rag_agents import BaseSimulation, recuperer
from temps import MondeTemporel
from simulation.agents.router import ContexteDecision, RouteurDecision
from simulation.core.horloge import SimTime


class MondeLaya(MondeTemporel):
    BUDGET_S2 = 1

    def __init__(self, rag_routage="aucun", **config):
        if (config.get("mode", "synchrone") != "synchrone"
                or config.get("strategie", "regles") != "regles" or config.get("rag")
                or config.get("mode_social", "legacy") != "legacy"
                or config.get("affectations") or config.get("decisions_sur_evenement")):
            raise ValueError("Configuration incompatible avec le routage Laya")
        if rag_routage not in ("aucun", "bm25", "vectoriel"):
            raise ValueError("Mode RAG de routage inconnu")
        super().__init__(**config)
        self.routeur = RouteurDecision(graine=config.get("graine", 42))
        self.modeles = {
            "S1": os.getenv("YUBABA_MODELE_S1", "qwen2.5:1.5b-instruct"),
            "S2": os.getenv("YUBABA_MODELE_S2", "qwen2.5:3b-instruct"),
        }
        self.budgets = {}
        self.derniers_routages = {}
        self.rag_routage = rag_routage
        self.lexical = BaseSimulation() if rag_routage != "aucun" else None
        self.vectoriel = None
        self.vectoriel_en_echec = False

    def metadonnees_decision(self, h):
        if h.nom not in self.agents_llm:
            return super().metadonnees_decision(h)
        route = self.derniers_routages.get(h.id)
        meta = dict(strategie_agent="laya", modele_prevu=None)
        if route:
            meta.update(modele_prevu=route["modele"], niveau_laya=route["niveau"],
                        source_laya=route["source"])
        return meta

    def _decisions(self, T, evts, risque):
        self.derniers_routages.clear()
        super()._decisions(T, evts, risque)

    def _documents_du_tour(self, h, T):
        if self.rag_routage == "aucun":
            return "aucun", []
        if self.rag_routage == "vectoriel" and not self.vectoriel_en_echec:
            try:
                from rag_pgvector import CorpusVectoriel
                if self.vectoriel is None:
                    self.vectoriel = CorpusVectoriel(self.lexical)
                return "vectoriel", recuperer(self.vectoriel, h, T)
            except (RuntimeError, ImportError) as exc:
                self.vectoriel_en_echec = True
                self.evenements_decision.append(dict(tour=T, type="erreur_technique",
                    habitant=h.nom, composant="rag_vectoriel", detail=str(exc), secours="bm25"))
        return "bm25", recuperer(self.lexical, h, T)

    def _decider(self, h, risque, a_vu_malade):
        if h.nom not in self.agents_llm or not any(l not in self.lieux_fermes for l in h.habituels):
            return super()._decider(h, risque, a_vu_malade)
        T = self.tour + 1
        instant = SimTime.from_minutes(self.tour * 180)
        jour, reste = self.budgets.get(h.id, (instant.jour, self.BUDGET_S2))
        if jour != instant.jour:
            reste = self.BUDGET_S2
        cas = self.bulletin()
        contexte = ContexteDecision(h.id, h.role, str(instant), {"lieu": h.lieu},
                                    "Symptômes observés récemment" if a_vu_malade else "",
                                    f"{cas} cas déclarés" if cas else None,
                                    h.confiance, reste, h.etat, h.lieu)
        debut = time.monotonic()
        choix = self.routeur.evaluer(contexte)
        duree = round(1000 * (time.monotonic() - debut), 1)
        niveau = choix.niveau.value
        self.budgets[h.id] = (instant.jour, choix.trace["budget_apres"])
        modele = self.modeles[niveau]
        rag, documents = self._documents_du_tour(h, T)
        self.documents_decision[h.nom] = documents
        ids = [r["doc"]["id"] for r in documents]
        if documents:
            self.evenements_decision.append(dict(tour=T, habitant=h.nom, type="rag",
                moteur_rag=rag, documents=[{k: r["doc"][k] for k in
                ("id", "jour", "source", "titre", "contenu")} for r in documents]))
        route = dict(niveau=niveau, source=choix.trace["source"], modele=modele,
                     probabilite_s2=choix.trace["p_escalade_oui"], budget_restant=choix.trace["budget_apres"],
                     moteur_rag=rag, documents=ids, ms=duree)
        self.derniers_routages[h.id] = route
        appels_avant = self.stats["appels"]
        resultat = self._decider_avec_modele(h, risque, a_vu_malade, modele)
        self.evenements_decision.append(dict(tour=T, habitant=h.nom, type="routage_laya", **route,
                                            appel_effectue=self.stats["appels"] > appels_avant,
                                            decision_llm=resultat[1] == "LLM"))
        return resultat

    def close(self, timeout=.05):
        super().close(timeout)
        if self.vectoriel is not None:
            self.vectoriel.close()
            self.vectoriel = None
