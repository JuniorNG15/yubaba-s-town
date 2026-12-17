"""Tests d'intégration — contrat d'événement (enveloppe v1 avec sim_time chaîne)."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from simulation.core.contrat import envelopper, valider


def test_envelopper_generer_sim_time_par_defaut():
    """Si sim_time absent, générer J0 · 00:00 par défaut."""
    e = envelopper(
        {"type": "init", "habitant": "A01", "agent_id": "corvale-001"},
        run_id="run-001",
        sequence=0,
    )
    assert e["sim_time"] == "J0 · 00:00"
    assert e["event_type"] == "init"
    assert e["agent_id"] == "corvale-001"
    assert e["run_id"] == "run-001"
    assert e["sequence"] == 0
    assert e["schema_version"] == 1
    valider(e)


def test_envelopper_sim_time_personnalise():
    """sim_time personnalisé conservé."""
    e = envelopper(
        {"type": "agent.health.changed", "habitant": "A01", "agent_id": "corvale-001",
         "sim_time": "J3 · 14:00"},
        run_id="run-002",
        sequence=1,
    )
    assert e["sim_time"] == "J3 · 14:00"


def test_valider_rejette_sim_time_invalide():
    """sim_time invalide rejeté par envelopper (qui appelle valider en interne)."""
    try:
        envelopper(
            {"type": "init", "habitant": "A01", "agent_id": "corvale-001",
             "sim_time": "invalide"},
            run_id="run-003",
            sequence=0,
        )
        assert False, "Devrait lever ValueError"
    except ValueError:
        pass


def test_valider_rejette_champ_reserve_dans_payload():
    """Les champs réservés ne peuvent pas apparaître dans le payload."""
    # Construit manuellement un envelope avec un champ réservé dans le payload
    e = {
        "event_id": "uuid-test",
        "event_type": "init",
        "schema_version": 1,
        "run_id": "run-004",
        "agent_id": "corvale-001",
        "sim_time": "J0 · 00:00",
        "processed_at": "2026-11-26T14:30:00+00:00",
        "payload": {"event_id": "injection-interdite"},  # champ réservé dans payload
        "sequence": 0,
    }
    try:
        valider(e)
        assert False, "Devrait lever ValueError (event_id dans payload)"
    except ValueError:
        pass


def test_envelopes_sont_uniques():
    """Deux enveloppes pour le même événement ont des event_id différents."""
    e1 = envelopper(
        {"type": "init", "habitant": "A01", "agent_id": "corvale-001"},
        run_id="run-005",
        sequence=0,
    )
    e2 = envelopper(
        {"type": "init", "habitant": "A01", "agent_id": "corvale-001"},
        run_id="run-005",
        sequence=0,
    )
    assert e1["event_id"] != e2["event_id"]


if __name__ == "__main__":
    test_envelopper_generer_sim_time_par_defaut()
    test_envelopper_sim_time_personnalise()
    test_valider_rejette_sim_time_invalide()
    test_valider_rejette_champ_reserve_dans_payload()
    test_envelopes_sont_uniques()
    print("✅ Tous les tests contrat passent")
