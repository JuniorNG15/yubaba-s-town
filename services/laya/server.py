"""Service Laya — modèle de décision open-weight via Ollama.

Implémente le contrat Laya décrit dans l'architecture (§6.4) :
- Entrée : contexte + questions typées (yes_no, choice, score)
- Sortie : probabilités calibrées (oui/non, choix, score 0-1)

Contrairement à l'implémentation simulée historique, ce service appelle un
vrai modèle de langage via Ollama (par défaut qwen2.5:1.5b-instruct).
Si Ollama est indisponible, un repli heuristique déterministe est utilisé.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import urllib.error
import urllib.request
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Laya Decision Service", version="2.0.0")

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
LAYA_MODEL = os.environ.get("LAYA_MODEL", "qwen2.5:1.5b-instruct")
LAYA_TIMEOUT = float(os.environ.get("LAYA_TIMEOUT", "60.0"))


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
    modele: str | None = None  # modèle délégué par le routeur Laya


class LayaResponse(BaseModel):
    escalade: dict[str, float]  # {"oui": 0.87, "non": 0.13}
    raison: dict[str, float]    # {"contradiction": 0.62, "enjeu": 0.28, ...}
    confiance_source: float     # 0.0 - 1.0
    modele: str | None = None


# ---------------------------------------------------------------------------
# Moteur de décision déterministe (repli si Ollama indisponible)
# ---------------------------------------------------------------------------


def _seeded_rng(contexte: Contexte) -> random.Random:
    grain = f"{contexte.agent_id}:{contexte.sim_time}"
    seed = int(hashlib.sha256(grain.encode()).hexdigest()[:8], 16)
    return random.Random(seed)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _evaluer_escalade(c: Contexte, rng: random.Random) -> dict[str, float]:
    score = 0.0
    if c.etat_sante not in ("S",):
        score += 1.2
    if c.bulletin_dispensaire:
        score += 0.6
    if c.perception:
        score += 0.7
    if c.bulletin_dispensaire and c.perception and c.confiance_dispensaire < 0.5:
        score += 0.8
    if c.confiance_dispensaire < 0.3:
        score += 0.5
    if c.budget_s2_restant <= 0:
        score += 0.3
    elif c.budget_s2_restant <= 2:
        score += 0.1
    if c.role in ("soignante", "commerçant"):
        score += 0.3

    p_oui = _sigmoid(score)
    p_non = 1.0 - p_oui
    jitter = (rng.random() - 0.5) * 0.02
    p_oui = min(0.99, max(0.01, p_oui + jitter))
    p_non = 1.0 - p_oui
    return {"oui": round(p_oui, 3), "non": round(p_non, 3)}


def _evaluer_raison(c: Contexte, rng: random.Random) -> dict[str, float]:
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
    base = c.confiance_dispensaire
    if c.bulletin_dispensaire and c.perception:
        base *= 0.8
    if c.etat_sante not in ("S",):
        base *= 0.9
    jitter = (rng.random() - 0.5) * 0.05
    return round(min(1.0, max(0.0, base + jitter)), 3)


# ---------------------------------------------------------------------------
# Appel du vrai modèle via Ollama
# ---------------------------------------------------------------------------


_SYSTEME = (
    "Tu es Laya, un routeur de décision pour une simulation multi-agents. "
    "Tu reçois le contexte d'un agent et des questions typées. "
    "Tu dois répondre UNIQUEMENT par un objet JSON valide, sans texte avant ni après. "
    "Champs attendus :\n"
    "- \"escalade\": {\"oui\": float 0-1, \"non\": float 0-1} (oui + non = 1.0)\n"
    "- \"raison\": {\"routine\": float, \"enjeu\": float, \"contradiction\": float, "
    "\"nouveaute\": float, \"bascule_croyance\": float, \"budget_epuise\": float} "
    "(somme = 1.0)\n"
    "- \"confiance_source\": float 0-1\n"
)


def _construire_prompt(c: Contexte, questions: list[Question]) -> str:
    parties = [
        "Contexte de l'agent :",
        f"  agent_id: {c.agent_id}",
        f"  role: {c.role}",
        f"  sim_time: {c.sim_time}",
        f"  perception: {c.perception or '(aucune)'}",
        f"  bulletin_dispensaire: {c.bulletin_dispensaire or '(aucun)'}",
        f"  confiance_dispensaire: {c.confiance_dispensaire}",
        f"  budget_s2_restant: {c.budget_s2_restant}",
        f"  etat_sante: {c.etat_sante}",
        f"  plan_actuel: {c.plan_actuel}",
        "",
        "Questions à traiter :",
    ]
    for q in questions:
        ligne = f"  - {q.id} ({q.type}): {q.enonce or '(sans énoncé)'}"
        if q.options:
            ligne += f" options={q.options}"
        if q.min is not None or q.max is not None:
            ligne += f" intervalle=[{q.min}, {q.max}]"
        parties.append(ligne)
    parties.append("")
    parties.append("Réponds uniquement par l'objet JSON demandé.")
    return "\n".join(parties)


_SCHEMA_OLLAMA = {
    "type": "object",
    "properties": {
        "escalade": {
            "type": "object",
            "properties": {
                "oui": {"type": "number"},
                "non": {"type": "number"},
            },
            "required": ["oui", "non"],
        },
        "raison": {
            "type": "object",
            "properties": {
                "routine": {"type": "number"},
                "enjeu": {"type": "number"},
                "contradiction": {"type": "number"},
                "nouveaute": {"type": "number"},
                "bascule_croyance": {"type": "number"},
                "budget_epuise": {"type": "number"},
            },
            "required": [
                "routine",
                "enjeu",
                "contradiction",
                "nouveaute",
                "bascule_croyance",
                "budget_epuise",
            ],
        },
        "confiance_source": {"type": "number"},
    },
    "required": ["escalade", "raison", "confiance_source"],
}


def _normaliser_reponse(donnees: dict[str, Any]) -> dict[str, Any]:
    escalade = donnees.get("escalade", {})
    oui = float(escalade.get("oui", 0.5))
    non = float(escalade.get("non", 0.5))
    total = oui + non or 1.0
    escalade_n = {"oui": round(oui / total, 3), "non": round(non / total, 3)}

    raison = donnees.get("raison", {})
    raisons_attendues = [
        "routine",
        "enjeu",
        "contradiction",
        "nouveaute",
        "bascule_croyance",
        "budget_epuise",
    ]
    raison_n = {}
    somme = 0.0
    for cle in raisons_attendues:
        v = max(0.0, float(raison.get(cle, 0.0)))
        raison_n[cle] = v
        somme += v
    if somme <= 0:
        raison_n = {k: 1.0 / len(raisons_attendues) for k in raisons_attendues}
        somme = 1.0
    raison_n = {k: round(v / somme, 3) for k, v in raison_n.items()}

    confiance = max(0.0, min(1.0, float(donnees.get("confiance_source", 0.5))))

    return {
        "escalade": escalade_n,
        "raison": raison_n,
        "confiance_source": round(confiance, 3),
    }


def _extraire_json(texte: str) -> dict[str, Any] | None:
    debut = texte.find("{")
    fin = texte.rfind("}")
    if debut == -1 or fin == -1 or fin < debut:
        return None
    bloc = texte[debut : fin + 1]
    try:
        return json.loads(bloc)
    except (json.JSONDecodeError, ValueError):
        return None


def _appel_ollama(c: Contexte, questions: list[Question]) -> dict[str, Any] | None:
    payload = {
        "model": LAYA_MODEL,
        "messages": [
            {"role": "system", "content": _SYSTEME},
            {"role": "user", "content": _construire_prompt(c, questions)},
        ],
        "stream": False,
        "format": _SCHEMA_OLLAMA,
        "options": {"temperature": 0},
    }
    try:
        req = urllib.request.Request(
            f"{OLLAMA_URL}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=LAYA_TIMEOUT) as r:
            reponse = json.load(r)
        contenu = reponse.get("message", {}).get("content", "")
        donnees = _extraire_json(contenu)
        if donnees is None:
            return None
        return _normaliser_reponse(donnees)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError):
        return None


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


QUESTIONS_DEFAUT = [
    Question(
        id="escalade",
        type="yes_no",
        enonce="Cette situation nécessite-t-elle une délibération (S2) ?",
    ),
    Question(
        id="raison",
        type="choice",
        enonce="Quel est le motif dominant de l'escalade ?",
        options=["routine", "enjeu", "contradiction", "nouveaute", "bascule_croyance", "budget_epuise"],
    ),
    Question(
        id="confiance_source",
        type="score",
        enonce="Quel est le score de confiance dans la source d'information ?",
        min=0,
        max=1,
    ),
]


@app.post("/decider", response_model=LayaResponse)
async def decider(req: LayaRequest) -> LayaResponse:
    c = req.contexte
    questions = req.questions or QUESTIONS_DEFAUT

    # 1. Essayer le vrai modèle via Ollama
    reponse_ollama = _appel_ollama(c, questions)
    if reponse_ollama is not None:
        return LayaResponse(
            escalade=reponse_ollama["escalade"],
            raison=reponse_ollama["raison"],
            confiance_source=reponse_ollama["confiance_source"],
            modele=LAYA_MODEL,
        )

    # 2. Repli heuristique déterministe si Ollama est indisponible
    rng = _seeded_rng(c)
    return LayaResponse(
        escalade=_evaluer_escalade(c, rng),
        raison=_evaluer_raison(c, rng),
        confiance_source=_evaluer_confiance_source(c, rng),
        modele="heuristique",
    )


@app.get("/health")
async def health():
    return {"status": "ok", "service": "laya", "modele": LAYA_MODEL}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8081)
