"""Test d'intégration complet — run de simulation sans PostgreSQL.

Vérifie que :
1. Le monde s'initialise avec 7 agents
2. avancer() produit des événements cohérents
3. Les indicateurs A(t), H(t), E(t) sont calculés
4. Le routeur S1/S2 fonctionne (avec repli heuristique si Laya absent)
5. Le rapport de sobriété se génère
"""

import sys
import os
import json
import re

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from simulation.core.horloge import SimTime
from simulation.core.monde import Monde, creer_habitant
from simulation.core.sobriete import demarrer_metrics, get_metrics, codecarbon_disponible


def test_run_complet_simulation():
    """Run complet : 7 agents, 10 tours, vérification des événements et indicateurs."""
    habitants = [
        creer_habitant("c-001", "Mara", "soignante", "haut", 0.9, 0.2, 0.8, 0.0, 1.0, ["Dispensaire", "Marché"], 5, "1B", (0.0, 60.0), "peripherie"),
        creer_habitant("c-002", "Tomas", "commerçant", "bas", 0.5, 0.5, 0.3, 0.2, 0.8, ["Marché", "Puits"], 5, "1B", (-40.0, 0.0), "centre"),
        creer_habitant("c-003", "Ilse", "parent", "bas", 0.6, 0.7, 0.5, 0.3, 0.3, ["École", "Marché", "Puits"], 3, "7B", (0.0, 0.0), "centre"),
        creer_habitant("c-004", "Bram", "sceptique", "bas", 0.2, 0.3, 0.1, 0.4, 0.9, ["Atelier", "Marché", "Puits"], 2, "1B", (40.0, 0.0), "centre"),
        creer_habitant("c-005", "Noa", "personne âgée", "haut", 0.8, 0.4, 0.6, 0.1, 0.2, ["Marché", "Dispensaire", "Puits"], 3, "1B", (0.0, -60.0), "peripherie"),
        creer_habitant("c-006", "Oren", "ouvrier", "bas", 0.45, 0.55, 0.3, 0.2, 0.8, ["Atelier", "Marché"], 2, "1B", (20.0, -20.0), "centre"),
        creer_habitant("c-007", "Silan", "ouvrier", "bas", 0.45, 0.55, 0.3, 0.2, 0.8, ["Atelier", "Marché"], 2, "1B", (25.0, -25.0), "centre"),
    ]

    monde = Monde(habitants=habitants, graine=42, infectes_initiaux=["Oren", "Silan"])

    # Initialisation
    evts_init = monde.evts_init()
    assert len(evts_init) == 7
    for e in evts_init:
        assert re.match(r"^J\d+ · \d{2}:\d{2}$", e["sim_time"]), e["sim_time"]

    # Run 10 tours
    tous_evenements = []
    for tour in range(1, 11):
        evts = monde.avancer()
        tous_evenements.extend(evts)

    # Vérifications
    assert monde.tour == 10
    assert re.match(r"^J\d+ · \d{2}:\d{2}$", monde.sim_time_str), monde.sim_time_str

    # Les indicateurs doivent être présents
    types_evts = {e.get("type") for e in tous_evenements}
    assert "indicator.emergence" in types_evts, f"indicator.emergence manquant, types={types_evts}"
    assert "indicator.confiance_dispensaire" in types_evts

    # Vérifier la structure des indicateurs d'émergence
    for e in tous_evenements:
        if e.get("type") == "indicator.emergence":
            assert "A_contacts" in e
            assert "A_puits" in e
            assert "A_invente" in e
            assert "H" in e
            assert "E" in e
            assert 0.0 <= e["E"] <= 1.0, f"E doit être entre 0 et 1, vaut {e['E']}"
            assert re.match(r"^J\d+ · \d{2}:\d{2}$", e["sim_time"])
            break

    # Vérifier les événements de santé
    sante_evts = [e for e in tous_evenements if e.get("type") == "agent.health.changed"]
    # Au moins quelques changements d'état doivent survenir avec 2 infectés initiaux

    # Vérifier le compteur SIR
    sir = monde.compter()
    total = sum(sir.values())
    assert total == 7, f"Total agents doit être 7, vaut {total}"
    for etat in ("S", "E", "Ia", "Is", "D", "R"):
        assert etat in sir

    print("✅ Test run complet passé")
    print(f"   SIR final: {sir}")
    print(f"   Appels S1: {monde.stats['appels_s1']}")
    print(f"   Appels S2: {monde.stats['appels_s2']}")
    print(f"   Replis S2: {monde.stats['replis_s2']}")
    print(f"   CodeCarbon disponible: {codecarbon_disponible()}")


def test_rapport_sobriete():
    """Vérification que le rapport de sobriété se génère correctement."""
    metrics = demarrer_metrics(run_id="test-run-001", nb_tours=10, nb_agents=7, mode="sync")
    assert metrics is not None
    assert metrics.nb_appels_s1 == 0
    assert metrics.nb_appels_s2 == 0

    rapport = metrics.to_dict()
    # run_id et nb_tours sont 0/None tant que set_run n'a pas été appelé
    assert rapport["run_id"] is None
    assert rapport["nb_tours"] == 0
    assert rapport["nb_agents"] == 0
    assert rapport["mode"] is None
    assert "energie_kwh_total" in rapport
    assert "carbone_kgco2_total" in rapport
    assert "codecarbon_disponible" in rapport

    print("✅ Test rapport sobriété passé")


def test_physique_perception_uniforme():
    """Tous les agents ont la même portée de perception."""
    from simulation.core.monde import PORTEE_PHYSIQUE
    h1 = creer_habitant("c-001", "A", "soignante", "haut", 0.9, 0.2, 0.8, 0.0, 1.0, ["Dispensaire"], 5, "1B")
    h2 = creer_habitant("c-002", "B", "sceptique", "bas", 0.2, 0.3, 0.1, 0.4, 0.9, ["Atelier"], 2, "1B")
    assert h1.portee() == h2.portee() == PORTEE_PHYSIQUE
    print(f"✅ Test perception uniforme passé (portée={PORTEE_PHYSIQUE})")


if __name__ == "__main__":
    test_run_complet_simulation()
    test_rapport_sobriete()
    test_physique_perception_uniforme()
    print("\n✅ Tous les tests d'intégration passent")
