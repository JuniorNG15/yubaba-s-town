"""Tests d'intégration — client Laya (appel HTTP + repli heuristique)."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from simulation.agents.laya_client import LayaClient


def test_laya_indisponible_retourne_heuristique():
    """Si Laya n'est pas joignable, repli heuristique sans lever d'exception."""
    client = LayaClient(url="http://localhost:9999/decider", timeout=0.2)
    contexte = {
        "agent_id": "A01",
        "role": "soignante",
        "sim_time": "J1 · 10:00",
        "position": {"x": 0, "y": 0, "zone": "centre"},
        "perception": "un voisin semble malade",
        "bulletin_dispensaire": "3 cas déclarés",
        "confiance_dispensaire": 0.3,
        "budget_s2_restant": 2,
        "etat_sante": "Is",
        "plan_actuel": "aller au dispensaire",
    }
    questions = [
        {"id": "escalade", "type": "yes_no", "enonce": "Escalade ?"},
        {"id": "raison", "type": "choice", "options": ["routine", "enjeu", "contradiction"]},
        {"id": "confiance_source", "type": "score", "min": 0, "max": 1},
    ]
    reponse = client.evaluer(contexte, questions)
    assert "escalade" in reponse
    assert "raison" in reponse
    assert "confiance_source" in reponse
    assert reponse.get("_source") == "heuristique"
    assert 0.0 <= reponse["escalade"]["oui"] <= 1.0
    assert 0.0 <= reponse["escalade"]["non"] <= 1.0
    assert abs(reponse["escalade"]["oui"] + reponse["escalade"]["non"] - 1.0) < 0.001


def test_laya_champs_requis():
    """La réponse contient tous les champs du contrat Laya."""
    client = LayaClient(url="http://localhost:9999/decider", timeout=0.2)
    reponse = client.evaluer(
        {"agent_id": "A", "role": "r", "sim_time": "J0 · 00:00",
         "position": {}, "perception": "", "bulletin_dispensaire": None,
         "confiance_dispensaire": 0.5, "budget_s2_restant": 1,
         "etat_sante": "S", "plan_actuel": "x"},
        [],
    )
    assert "escalade" in reponse
    assert "oui" in reponse["escalade"]
    assert "non" in reponse["escalade"]
    assert "raison" in reponse
    assert "confiance_source" in reponse
    assert 0.0 <= reponse["confiance_source"] <= 1.0


if __name__ == "__main__":
    test_laya_indisponible_retourne_heuristique()
    test_laya_champs_requis()
    print("✅ Tous les tests laya_client passent")
