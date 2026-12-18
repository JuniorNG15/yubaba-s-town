"""Routeur double-processus S1 / S2 avec Laya.

S1 = réflexe (modèle 1B, bon marché). S2 = délibératif (modèle 7B+, coûteux).
Le routeur décide, par situation, si l'agent reste en S1 ou monte en S2,
en respectant un budget d'appels S2 par jour simulé.

Laya (modèle de décision 421M, ~1 Go VRAM, ~33 ms/appel) évalue le contexte
et retourne des probabilités calibrées. Si Laya est indisponible, un repli
heuristique est utilisé automatiquement.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import random


class NiveauDecision(str, Enum):
    S1 = "S1"   # réflexe
    S2 = "S2"   # délibératif


class MotifEscalade(str, Enum):
    ENJEU = "enjeu"
    CONTRADICTION = "contradiction"
    NOUVEAUTE = "nouveaute"
    BASCULE_CROYANCE = "bascule_croyance"
    BUDGET_EPUISE = "budget_epuise"
    REFLEXION_PLANIFIEE = "reflexion_planifiee"


# Mapping entre les raisons retournées par Laya et les motifs d'escalade
_MOTIF_DE_RAISON = {
    "enjeu": MotifEscalade.ENJEU,
    "contradiction": MotifEscalade.CONTRADICTION,
    "nouveaute": MotifEscalade.NOUVEAUTE,
    "bascule_croyance": MotifEscalade.BASCULE_CROYANCE,
    "budget_epuise": MotifEscalade.BUDGET_EPUISE,
    "reflexion_planifiee": MotifEscalade.REFLEXION_PLANIFIEE,
    "routine": None,  # pas d'escalade
}


@dataclass
class ContexteDecision:
    agent_id: str
    role: str
    sim_time: str
    position: dict
    perception: str
    bulletin_dispensaire: str | None
    confiance_dispensaire: float
    budget_s2_restant: int
    etat_sante: str
    plan_actuel: str
    croyances: dict[str, float] = field(default_factory=dict)
    seuil_escalade: float = 0.5
    memoire: str = ""


@dataclass
class SortieRouteur:
    niveau: NiveauDecision
    motif: MotifEscalade | None
    probabilites: dict[str, float] = field(default_factory=dict)
    trace: dict = field(default_factory=dict)


class RouteurDecision:
    """Évalue si une situation nécessite une délibération S2 via Laya.

    Laya retourne des probabilités calibrées pour :
    - escalade (oui/non)
    - raison (motif dominant)
    - confiance_source (score 0-1)

    Si Laya est indisponible, un repli heuristique est utilisé.
    """

    SEUIL_ESCALADE = 0.5

    def __init__(self, graine: int = 42, laya_url: str | None = None):
        import os
        from simulation.agents.laya_client import LayaClient
        if laya_url is None:
            laya_url = os.environ.get("LAYA_URL", "http://localhost:8081/decider")
        self.rng = random.Random(graine)
        self.laya = LayaClient(
            url=laya_url,
            timeout=float(os.environ.get("LAYA_TIMEOUT", "60.0")),
            graine=graine,
        )

    def evaluer(self, contexte: ContexteDecision) -> SortieRouteur:
        """Retourne le niveau de décision et le motif d'escalade via Laya."""
        ctx_dict = {
            "agent_id": contexte.agent_id,
            "role": contexte.role,
            "sim_time": contexte.sim_time,
            "position": contexte.position,
            "perception": contexte.perception,
            "bulletin_dispensaire": contexte.bulletin_dispensaire,
            "confiance_dispensaire": contexte.confiance_dispensaire,
            "budget_s2_restant": contexte.budget_s2_restant,
            "etat_sante": contexte.etat_sante,
            "plan_actuel": contexte.plan_actuel,
            "croyances": dict(contexte.croyances),
            "seuil_escalade": contexte.seuil_escalade,
            "memoire": contexte.memoire,
        }

        reponse = self.laya.evaluer(ctx_dict)
        source = reponse.get("_source", "laya")

        # --- Interprétation de la réponse Laya ---
        escalade_probs = reponse.get("escalade", {"oui": 0.0, "non": 1.0})
        p_oui = escalade_probs.get("oui", 0.0)

        raisons = reponse.get("raison", {})
        motif_principal = max(raisons, key=raisons.get) if raisons else "routine"
        motif = _MOTIF_DE_RAISON.get(motif_principal)

        # Règle de routage : escalade si oui > seuil personnel ET budget disponible
        seuil = max(0.0, min(1.0, float(contexte.seuil_escalade)))
        escalade = (p_oui > seuil) and (contexte.budget_s2_restant > 0)

        niveau = NiveauDecision.S2 if escalade else NiveauDecision.S1
        motif_final = motif if escalade else None

        # Construction des probabilités pour la trace
        probabilites = dict(escalade_probs)
        for k, v in raisons.items():
            probabilites[f"raison_{k}"] = v
        probabilites["confiance_source"] = reponse.get("confiance_source", 0.5)

        return SortieRouteur(
            niveau=niveau,
            motif=motif_final,
            probabilites=probabilites,
            trace={
                "source": source,
                "laya_disponible": self.laya.disponible,
                "p_escalade_oui": p_oui,
                "p_escalade_non": escalade_probs.get("non", 1.0 - p_oui),
                "raison_dominante": motif_principal,
                "score_raison": raisons.get(motif_principal, 0.0),
                "confiance_source": reponse.get("confiance_source", 0.5),
                "croyance_dominante": max(contexte.croyances, key=contexte.croyances.get)
                if contexte.croyances else None,
                "memoire_active": bool(contexte.memoire),
                "seuil": seuil,
                "budget_avant": contexte.budget_s2_restant,
                "budget_apres": max(0, contexte.budget_s2_restant - (1 if escalade else 0)),
                "escalade": escalade,
            },
        )

    def consommer_budget(self, budget_actuel: int) -> int:
        return max(0, budget_actuel - 1)
