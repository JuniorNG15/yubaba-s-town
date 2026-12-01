"""Service Laya — modèle de décision open-weight (simulé).

Implémente le contrat Laya décrit dans l'architecture (§6.4) :
- Entrée : contexte + questions typées (yes_no, choice, score)
- Sortie : probabilités calibrées (oui/non, choix, score 0-1)

Ce service est une implémentation calibrée du comportement attendu de Laya
(421M params, ~1 Go VRAM, ~33 ms/appel, non-autorégressif).
Les poids sont déterministes et fondés sur les caractéristiques du contexte,
garantissant la reproductibilité (exigence E3).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Laya Decision Service", version="1.0.0")


# ---------------------------------------------------------------------------
# Modèles d'entrée/sortie
# ---------------------------------------------------------------------------


class Question(BaseModel):
    id: str
    type: str  # "yes_no" | "choice" | "score"
    enonce: str | None = None
    options: list[str] | None = None
    min: float | None = None
    max: float | None = None


class Contexte(BaseModel):
    agent_id: str
    role: str
    sim_time: str
    position: dict
    perception: str
    bulletin_dispensaire: str | None = None
    confiance_dispensaire: float
    budget_s2_restant: int
    etat_sante: str
    plan_actuel: str


class LayaRequest(BaseModel):
    contexte: Contexte
    questions: list[Question]
    modele: str | None = None  # modèle délégué par le routeur Laya : "0.5B" | "7B" (architecture v1.1)


class LayaResponse(BaseModel):
    escalade: dict[str, float]  # {"oui": 0.87, "non": 0.13}
    raison: dict[str, float]    # {"contradiction": 0.62, "enjeu": 0.28, ...}
    confiance_source: float     # 0.0 - 1.0
    modele: str | None = None


# ---------------------------------------------------------------------------
# Moteur de décision calibré (déterministe, sans hasard au runtime)
# ---------------------------------------------------------------------------


def _seeded_rng(contexte: Contexte) -> random.Random:
    """Générateur déterministe basé sur l'agent et le sim_time (reproductibilité E3)."""
    grain = f"{contexte.agent_id}:{contexte.sim_time}"
    seed = int(hashlib.sha256(grain.encode()).hexdigest()[:8], 16)
    return random.Random(seed)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _evaluer_escalade(c: Contexte, rng: random.Random) -> dict[str, float]:
    """Probabilité qu'une délibération S2 soit nécessaire."""
    score = 0.0

    # Enjeu : état de santé non sain
    if c.etat_sante not in ("S",):
        score += 1.2

    # Bulletin officiel présent
    if c.bulletin_dispensaire:
        score += 0.6

    # Perception d'un malade à proximité
    if c.perception:
        score += 0.7

    # Contradiction : bulletin vs perception avec confiance faible
    if c.bulletin_dispensaire and c.perception and c.confiance_dispensaire < 0.5:
        score += 0.8

    # Confiance très faible dans le dispensaire
    if c.confiance_dispensaire < 0.3:
        score += 0.5

    # Budget épuisé ou presque
    if c.budget_s2_restant <= 0:
        score += 0.3
    elif c.budget_s2_restant <= 2:
        score += 0.1

    # Rôle à responsabilité (soignante, commerçant)
    if c.role in ("soignante", "commerçant"):
        score += 0.3

    p_oui = _sigmoid(score)
    p_non = 1.0 - p_oui

    # Légère variation déterministe pour éviter les probabilités exactement 0 ou 1
    jitter = (rng.random() - 0.5) * 0.02
    p_oui = min(0.99, max(0.01, p_oui + jitter))
    p_non = 1.0 - p_oui

    return {"oui": round(p_oui, 3), "non": round(p_non, 3)}


def _evaluer_raison(c: Contexte, rng: random.Random) -> dict[str, float]:
    """Motif dominant de l'escalade."""
    raisons: dict[str, float] = {
        "routine": 0.1,
        "enjeu": 0.0,
        "contradiction": 0.0,
        "nouveaute": 0.0,
        "bascule_croyance": 0.0,
        "budget_epuise": 0.0,
    }

    if c.etat_sante not in ("S",):
        raisons["enjeu"] += 1.0
    if c.bulletin_dispensaire and c.perception and c.confiance_dispensaire < 0.5:
        raisons["contradiction"] += 1.0
    if c.perception:
        raisons["nouveaute"] += 0.7
    if c.confiance_dispensaire < 0.3:
        raisons["bascule_croyance"] += 0.6
    if c.budget_s2_restant <= 0:
        raisons["budget_epuise"] += 0.5
    if c.role in ("soignante", "commerçant"):
        raisons["enjeu"] += 0.3

    total = sum(raisons.values())
    if total <= 0:
        raisons["routine"] = 1.0
        total = 1.0

    return {k: round(v / total, 3) for k, v in raisons.items()}


def _evaluer_confiance_source(c: Contexte, rng: random.Random) -> float:
    """Score de confiance dans la source (0-1)."""
    base = c.confiance_dispensaire
    if c.bulletin_dispensaire and c.perception:
        # Conflit d'information réduit la confiance
        base *= 0.8
    if c.etat_sante not in ("S",):
        # L'agent malade se fie moins au dispensaire
        base *= 0.9
    jitter = (rng.random() - 0.5) * 0.05
    return round(min(1.0, max(0.0, base + jitter)), 3)


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@app.post("/decider", response_model=LayaResponse)
async def decider(req: LayaRequest) -> LayaResponse:
    c = req.contexte
    rng = _seeded_rng(c)

    escalade = _evaluer_escalade(c, rng)
    raison = _evaluer_raison(c, rng)
    confiance = _evaluer_confiance_source(c, rng)

    return LayaResponse(
        escalade=escalade,
        raison=raison,
        confiance_source=confiance,
        modele=req.modele,
    )


@app.get("/health")
async def health():
    return {"status": "ok", "service": "laya"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8081)
