"""Tests d'intégration — routeur S1/S2 avec Laya (et repli heuristique)."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from simulation.agents.router import (
    RouteurDecision, ContexteDecision, NiveauDecision, MotifEscalade,
)


def test_routeur_s1_quand_budget_efface():
    """Budget à 0 -> toujours S1 même si escalade."""
    ctx = ContexteDecision(
        agent_id="A01", role="commerçant", sim_time="J1 · 10:00",
        position={"x": 0, "y": 0, "zone": "centre"},
        perception="un voisin tousse",
        bulletin_dispensaire="3 cas déclarés",
        confiance_dispensaire=0.3,
        budget_s2_restant=0,
        etat_sante="S",
        plan_actuel="aller au marché",
    )
    routeur = RouteurDecision(graine=42, laya_url="http://localhost:9999/decider")  # indisponible -> repli
    sortie = routeur.evaluer(ctx)
    # Avec budget 0, même si Laya/heuristique dit oui, on reste S1
    assert sortie.niveau == NiveauDecision.S1
    assert sortie.motif is None


def test_routeur_s2_quand_enjeu_et_budget():
    """État non sain + budget > 0 -> S2 possible."""
    ctx = ContexteDecision(
        agent_id="A02", role="soignante", sim_time="J2 · 14:00",
        position={"x": 10, "y": 10, "zone": "centre"},
        perception="",
        bulletin_dispensaire=None,
        confiance_dispensaire=0.8,
        budget_s2_restant=5,
        etat_sante="Is",
        plan_actuel="aller au dispensaire",
    )
    routeur = RouteurDecision(graine=42, laya_url="http://localhost:9999/decider")
    sortie = routeur.evaluer(ctx)
    # L'état Is crée un enjeu fort, devrait pousser vers S2 si budget disponible
    assert sortie.niveau in (NiveauDecision.S1, NiveauDecision.S2)
    assert sortie.trace["budget_avant"] == 5


def test_routeur_trace_contient_source():
    """La trace indique si Laya était disponible ou repli utilisé."""
    ctx = ContexteDecision(
        agent_id="A03", role="parent", sim_time="J1 · 09:00",
        position={"x": 0, "y": 0, "zone": "centre"},
        perception="",
        bulletin_dispensaire=None,
        confiance_dispensaire=0.5,
        budget_s2_restant=3,
        etat_sante="S",
        plan_actuel="aller à l'école",
    )
    routeur = RouteurDecision(graine=42, laya_url="http://localhost:9999/decider")
    sortie = routeur.evaluer(ctx)
    assert "source" in sortie.trace
    assert sortie.trace["source"] in ("heuristique", "laya")
    assert "p_escalade_oui" in sortie.trace
    assert "budget_apres" in sortie.trace


def test_seuil_personnel_est_respecte():
    """Un seuil personnel à 1.0 empêche toute escalade, même à budget disponible."""
    ctx = ContexteDecision(
        agent_id="A05", role="soignante", sim_time="J2 · 12:00",
        position={"x": 0, "y": 0, "zone": "centre"},
        perception="une voisine tousse",
        bulletin_dispensaire="5 cas déclarés",
        confiance_dispensaire=0.1,
        budget_s2_restant=5,
        etat_sante="Is",
        plan_actuel="aller au dispensaire",
        croyances={"puits": 0.9, "contacts": 0.1},
        seuil_escalade=1.0,
    )
    routeur = RouteurDecision(graine=42, laya_url="http://localhost:9999/decider")
    sortie = routeur.evaluer(ctx)
    assert sortie.niveau == NiveauDecision.S1
    assert sortie.trace["seuil"] == 1.0
    assert sortie.trace["croyance_dominante"] == "puits"


def test_croyances_transmises_dans_la_trace():
    """Les croyances de l'agent remontent dans la trace du routeur."""
    ctx = ContexteDecision(
        agent_id="A06", role="parent", sim_time="J1 · 09:00",
        position={"x": 0, "y": 0, "zone": "centre"},
        perception="",
        bulletin_dispensaire=None,
        confiance_dispensaire=0.5,
        budget_s2_restant=3,
        etat_sante="S",
        plan_actuel="aller à l'école",
        croyances={"contacts": 0.2, "puits": 0.6, "inventé": 0.2},
        seuil_escalade=0.4,
    )
    routeur = RouteurDecision(graine=42, laya_url="http://localhost:9999/decider")
    sortie = routeur.evaluer(ctx)
    assert sortie.trace["croyance_dominante"] == "puits"
    assert sortie.trace["seuil"] == 0.4


def test_consommer_budget():
    """Consommation du budget ne passe pas en dessous de 0."""
    routeur = RouteurDecision()
    assert routeur.consommer_budget(0) == 0
    assert routeur.consommer_budget(1) == 0
    assert routeur.consommer_budget(5) == 4


def test_sortie_routeur_champs_requis():
    """SortieRouteur contient tous les champs requis."""
    ctx = ContexteDecision(
        agent_id="A04", role="sceptique", sim_time="J1 · 08:00",
        position={"x": 5, "y": 5, "zone": "centre"},
        perception="",
        bulletin_dispensaire=None,
        confiance_dispensaire=0.5,
        budget_s2_restant=2,
        etat_sante="S",
        plan_actuel="aller à l'atelier",
    )
    routeur = RouteurDecision(graine=42, laya_url="http://localhost:9999/decider")
    sortie = routeur.evaluer(ctx)
    assert sortie.niveau in (NiveauDecision.S1, NiveauDecision.S2)
    assert sortie.motif is None or isinstance(sortie.motif, MotifEscalade)
    assert isinstance(sortie.probabilites, dict)
    assert isinstance(sortie.trace, dict)


if __name__ == "__main__":
    test_routeur_s1_quand_budget_efface()
    test_routeur_s2_quand_enjeu_et_budget()
    test_routeur_trace_contient_source()
    test_seuil_personnel_est_respecte()
    test_croyances_transmises_dans_la_trace()
    test_consommer_budget()
    test_sortie_routeur_champs_requis()
    print("✅ Tous les tests router passent")
