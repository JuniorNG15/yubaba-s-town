"""Système 2 — Délibératif (modèle 7B+).

Décisions coûteuses : croire à une rumeur, s'isoler, changer de plan, arbitrer.
Réservé aux situations qui engagent l'agent. Chaque appel consomme du budget S2.
Instrumenté CodeCarbon pour le suivi énergie/carbone par appel LLM.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from simulation.core.sobriete import CarbonTrackerLLM, get_metrics


@dataclass
class DecisionS2:
    choix: str
    raison: str
    confiance: float
    metadonnees: dict[str, Any] | None = None


class Systeme2:
    """Délibération via modèle lourd (7B+).

    Uniquement appelé quand le routeur escalade et que le budget S2 le permet.
    """

    def __init__(self, modele: str = "qwen2.5:7b-instruct", llm_client=None):
        self.modele = modele
        self.llm_client = llm_client
        self.appels: int = 0
        self.tokens_entree: int = 0
        self.tokens_sortie: int = 0

    def decidor(
        self,
        contexte: str,
        question: str,
        options: list[str],
    ) -> DecisionS2 | None:
        """Délibère et retourne une décision, ou None si indisponible."""
        self.appels += 1
        if self.llm_client is None:
            return None
        try:
            with CarbonTrackerLLM(modele=self.modele, tier="S2") as tracker:
                reponse = self.llm_client.decider(
                    systeme=(
                        "Tu es un agent en mode délibératif. Analyse la situation, "
                        "pèse le pour et le contre, et choisis l'option la plus raisonnable. "
                        "Réponds uniquement en JSON avec 'choix' et 'raison'."
                    ),
                    question=f"Contexte : {contexte}\n\nQuestion : {question}\nOptions : {', '.join(options)}",
                    options=options,
                    modele=self.modele,
                )
            if reponse and reponse.get("choix") in options:
                metriques = reponse.get("_metriques", {})
                self.tokens_entree += metriques.get("tokens_entree", 0)
                self.tokens_sortie += metriques.get("tokens_sortie", 0)
                # Remplir la mesure CodeCarbon
                mesure = tracker.mesure
                mesure.tokens_entree = metriques.get("tokens_entree", 0)
                mesure.tokens_sortie = metriques.get("tokens_sortie", 0)
                mesures = get_metrics()
                if mesures is not None:
                    mesures.ajouter_llm(mesure)
                return DecisionS2(
                    choix=reponse["choix"],
                    raison=reponse.get("raison", ""),
                    confiance=reponse.get("confiance", 0.8),
                    metadonnees=metriques,
                )
        except Exception:
            return None
        return None
