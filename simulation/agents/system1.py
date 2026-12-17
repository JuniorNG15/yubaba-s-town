"""Système 1 — Réflexe (modèle 1B).

Décisions rapides et bon marché : saluer, marcher, ouvrir boutique, manger.
Ne génère pas de délibération complexe. Retourne une action structurée.
Instrumenté CodeCarbon pour le suivi énergie/carbone par appel LLM.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from simulation.core.sobriete import CarbonTrackerLLM, get_metrics


@dataclass
class ActionS1:
    type_action: str          # "deplacer", "saluer", "ouvrir_boutique", "manger", "attendre"
    cible: str | None = None  # lieu ou agent cible
    raison: str = ""
    metadonnees: dict[str, Any] | None = None


class Systeme1:
    """Réflexe déterministe ou via modèle léger (1B).

    Délegate à un fournisseur LLM (Ollama 1B) pour les décisions simples,
    ou applique une règle par défaut si le modèle est indisponible.
    """

    def __init__(self, modele: str = "qwen2.5:1.5b-instruct", llm_client=None):
        self.modele = modele
        self.llm_client = llm_client
        self.appels: int = 0
        self.tokens_entree: int = 0
        self.tokens_sortie: int = 0

    def decidor(
        self,
        contexte: str,
        options: list[str],
        par_defaut: str,
    ) -> ActionS1:
        """Choisit une option parmi `options` via le modèle 1B.

        En cas d'échec, retourne `par_defaut`.
        """
        self.appels += 1
        if self.llm_client is not None:
            try:
                with CarbonTrackerLLM(modele=self.modele, tier="S1") as tracker:
                    reponse = self.llm_client.decider(
                        systeme="Tu es un agent en mode réflexe. Choisis l'action la plus appropriée parmi les options. Réponds uniquement le choix.",
                        question=f"Contexte : {contexte}\nOptions : {', '.join(options)}",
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
                    return ActionS1(
                        type_action="choix",
                        cible=reponse["choix"],
                        raison=reponse.get("raison", ""),
                        metadonnees=metriques,
                    )
            except Exception:
                pass
        return ActionS1(type_action="choix", cible=par_defaut, raison="Fallback S1")

    def action_par_defaut(self, role: str, lieu_actuel: str, lieux_habituels: list[str]) -> ActionS1:
        """Action réflexe par défaut sans appel LLM."""
        cible = lieux_habituels[0] if lieux_habituels else lieu_actuel
        return ActionS1(
            type_action="deplacer",
            cible=cible,
            raison=f"Routine {role} : se rendre à {cible}",
        )
