"""Ordonnanceur asynchrone : chaque agent agit à son propre rythme.

- Pas de barrier global : aucun agent n'attend que les autres finissent le pas t.
- Filtrage par sim_time : un agent ne traite que les événements dont sim_time <= son propre sim_time.
- Les réponses LLM sont appliquées dès qu'elles reviennent, sur un snapshot du monde à ce moment.
"""

from __future__ import annotations

import copy
import math
import time
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field


@dataclass
class AgentSnapshot:
    """Copie profonde de l'état d'un agent à un instant t, pour appel LLM asynchrone."""
    agent_id: str
    nom: str
    role: str
    position: tuple[float, float]
    zone: str
    etat_sante: str
    phenotyp: str | None
    croyance_contacts: float
    croyance_puits: float
    croyance_invente: float
    confiance_dispensaire: float
    budget_s2_restant: int
    habituels: list[str]
    sim_time: str


class AsyncScheduler:
    """Ordonnance les décisions des agents de manière asynchrone.

    Chaque agent a son propre rythme (tours entre deux décisions).
    Les appels LLM partent sur des snapshots profonds.
    """

    def __init__(self, max_workers: int = 2, delai_decision: float = 0.2):
        self.max_workers = max_workers
        self.delai_decision = delai_decision
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.taches: dict[str, any] = {}  # nom_agent -> future
        self.stats = dict(
            soumis=0, appliques=0, violations=0, delais_depasses=0,
            ignores=0, satures=0, abandonnees=0,
            arret_annulees=0, arret_en_cours=0, arret_terminees=0,
        )

    def snapshot_agent(self, agent) -> AgentSnapshot:
        return AgentSnapshot(
            agent_id=agent.id,
            nom=agent.nom,
            role=agent.role,
            position=agent.position,
            zone=agent.zone,
            etat_sante=agent.etat.etat.value,
            phenotyp=agent.etat.phenotype.value if agent.etat.phenotype else None,
            croyance_contacts=agent.croyance_contact,
            croyance_puits=agent.croyance_puits,
            croyance_invente=agent.croyance_invente,
            confiance_dispensaire=agent.confiance,
            budget_s2_restant=agent.budget_appels_s2,
            habituels=list(agent.habituels),
            sim_time=getattr(agent, '_sim_time', 'J0 · 00:00'),
        )

    def soumettre(self, nom_agent: str, travail_fn, *args, **kwargs):
        """Soumet une décision asynchrone pour un agent."""
        if len(self.taches) >= self.max_workers:
            self.stats["satures"] += 1
            return None
        future = self.executor.submit(travail_fn, *args, **kwargs)
        self.taches[nom_agent] = {
            "future": future,
            "debut": time.monotonic(),
            "expire": False,
        }
        self.stats["soumis"] += 1
        return future

    def verifier_termines(self) -> list[tuple[str, any]]:
        """Retourne la liste des tâches terminées (nom_agent, resultat)."""
        termines = []
        for nom, tache in list(self.taches.items()):
            fut = tache["future"]
            if fut.done():
                try:
                    resultat = fut.result()
                except Exception as exc:
                    resultat = exc
                termines.append((nom, resultat))
                del self.taches[nom]
                self.stats["appliques"] += 1
        return termines

    def verifier_depasse(self, nom_agent: str) -> bool:
        """Vérifie si une tâche en cours a dépassé son délai."""
        tache = self.taches.get(nom_agent)
        if not tache or tache["expire"]:
            return False
        if time.monotonic() - tache["debut"] > self.delai_decision:
            tache["expire"] = True
            self.stats["delais_depasses"] += 1
            self.stats["abandonnees"] += 1
            return True
        return False

    def close(self, timeout: float = 0.05):
        self.stats["arret_annulees"] += sum(
            1 for t in self.taches.values() if not t["future"].done()
        )
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.taches.clear()
