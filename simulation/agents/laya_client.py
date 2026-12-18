"""Client Laya — modèle de décision open-weight (421M, ~1 Go VRAM, ~33 ms/appel).

Laya n'est pas autorégressif : il ne génère pas de texte libre.
Il évalue un contexte contre des règles typées et retourne des probabilités
calibrées (choix, score, oui/non).

Contrat d'entrée :
  {
    "contexte": { agent_id, role, sim_time, position, perception, ... },
    "questions": [
      {"id": "escalade", "type": "yes_no", "enonce": "..."},
      {"id": "raison", "type": "choice", "options": [...]},
      {"id": "confiance_source", "type": "score", "min": 0, "max": 1}
    ]
  }

Sortie :
  {
    "escalade": {"oui": 0.87, "non": 0.13},
    "raison": {"contradiction": 0.62, "enjeu": 0.28, "routine": 0.05},
    "confiance_source": 0.41
  }

Si Laya est indisponible, un repli heuristique est utilisé.
"""

from __future__ import annotations

import json
import math
import random
import urllib.error
import urllib.request
from typing import Any


class LayaClient:
    """Client vers le service Laya (HTTP)."""

    def __init__(self, url: str = "http://localhost:8081/decider", timeout: float | None = None, graine: int = 42):
        import os

        self.url = url
        self.timeout = float(timeout if timeout is not None else os.environ.get("LAYA_TIMEOUT", "60.0"))
        self.rng = random.Random(graine)
        self.disponible = None  # None = non testé, True/False après premier appel

    def _appel_heuristique(self, contexte: dict, questions: list[dict]) -> dict[str, Any]:
        """Règle de repli si Laya est indisponible."""
        etat = contexte.get("etat_sante", "S")
        perception = contexte.get("perception", "")
        bulletin = contexte.get("bulletin_dispensaire")
        confiance = contexte.get("confiance_dispensaire", 0.5)
        budget = contexte.get("budget_s2_restant", 0)
        croyances = contexte.get("croyances") or {}
        dominante = max(croyances, key=croyances.get) if croyances else None
        rumorale = bool(dominante in ("puits", "inventé") and croyances.get(dominante, 0) >= 0.5)
        memoire = contexte.get("memoire")

        # Escalade : état non sain, bulletin, perception, confiance faible, budget
        p_oui = 0.0
        if etat != "S":
            p_oui += 0.4
        if bulletin:
            p_oui += 0.2
        if perception:
            p_oui += 0.2
        if confiance < 0.5:
            p_oui += 0.2
        if budget <= 0:
            p_oui += 0.1
        if rumorale:
            p_oui += 0.2
        if memoire:
            p_oui += 0.1
        p_oui = min(1.0, p_oui)
        p_non = 1.0 - p_oui

        # Raison dominante
        raisons = {}
        if perception:
            raisons["nouveaute"] = 0.4
        if bulletin and confiance < 0.5:
            raisons["contradiction"] = 0.5
        if etat != "S":
            raisons["enjeu"] = 0.6
        if confiance < 0.3:
            raisons["bascule_croyance"] = 0.4
        if rumorale:
            raisons["bascule_croyance"] = raisons.get("bascule_croyance", 0.0) + 0.5
        if memoire:
            raisons["reflexion_planifiee"] = raisons.get("reflexion_planifiee", 0.0) + 0.3
        if not raisons:
            raisons["routine"] = 0.5

        total = sum(raisons.values()) or 1.0
        raisons = {k: v / total for k, v in raisons.items()}
        motif_principal = max(raisons, key=raisons.get)

        return {
            "escalade": {"oui": round(p_oui, 3), "non": round(p_non, 3)},
            "raison": {k: round(v, 3) for k, v in raisons.items()},
            "confiance_source": round(confiance, 3),
            "_source": "heuristique",
            "_motif_principal": motif_principal,
        }

    def evaluer(self, contexte: dict, questions: list[dict] | None = None) -> dict[str, Any]:
        """Évalue le contexte via Laya, ou repli heuristique."""
        if questions is None:
            questions = [
                {"id": "escalade", "type": "yes_no", "enonce": "Cette situation nécessite-t-elle une délibération (S2) ?"},
                {"id": "raison", "type": "choice", "options": ["routine", "enjeu", "contradiction", "nouveaute", "bascule_croyance", "budget_epuise"]},
                {"id": "confiance_source", "type": "score", "min": 0, "max": 1},
            ]

        payload = {
            "contexte": contexte,
            "questions": questions,
        }

        # Tentative d'appel Laya
        try:
            req = urllib.request.Request(
                self.url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                reponse = json.load(r)
            escalade = reponse["escalade"]
            raison = reponse["raison"]
            scores = [escalade["oui"], escalade["non"], reponse["confiance_source"], *raison.values()]
            if not all(type(s) in (int, float) and math.isfinite(s) and 0 <= s <= 1 for s in scores):
                raise ValueError("Scores Laya invalides")
            self.disponible = True
            return {**reponse, "_source": "laya"}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.disponible = False
            return self._appel_heuristique(contexte, questions)
