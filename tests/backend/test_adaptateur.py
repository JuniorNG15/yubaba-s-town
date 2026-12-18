"""Tests de l'adaptateur d'événements moteur adapté -> Godot."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.adaptateur_evenements import adapter


def test_init_normalise_les_etats_rich_en_sir():
    evts = adapter({"type": "init", "habitant": "Mara", "agent_id": "a",
                    "etat": "Ia", "tour": 0})
    assert len(evts) == 1
    assert evts[0]["type"] == "init"
    assert evts[0]["etat"] == "I"


def test_health_changed_vers_contamination_et_guerison():
    contam = adapter({"type": "agent.health.changed", "habitant": "A",
                      "agent_id": "a", "previous_state": "E",
                      "new_state": "Ia", "tour": 3})
    assert contam[0]["type"] == "contamination"

    guerison = adapter({"type": "agent.health.changed", "habitant": "A",
                        "agent_id": "a", "previous_state": "Is",
                        "new_state": "R", "tour": 4})
    assert guerison[0]["type"] == "guerison"


def test_croyance_contacts_devient_contact():
    evts = adapter({"type": "agent.belief.changed", "habitant": "A",
                    "agent_id": "a", "cible": "contacts", "valeur": 0.7})
    assert evts[0]["type"] == "croyance"
    assert evts[0]["cible"] == "contact"
    assert evts[0]["valeur"] == 0.7


def test_indicateurs_exposes_au_format_godot():
    evts = adapter({"type": "indicator.emergence", "habitant": "Monde",
                    "agent_id": "monde", "S": 5, "I": 2, "R": 0,
                    "E": 0.25, "confiance": 0.6,
                    "A_contacts": 0.5, "A_puits": 0.3, "A_invente": 0.2,
                    "H": 1.0, "tour": 2})
    e = evts[0]
    assert e["type"] == "indicateurs"
    assert (e["S"], e["I"], e["R"]) == (5, 2, 0)
    assert e["accord"] == 0.5
    assert e["exactitude"] == 0.5
    assert e["contexte_commun"] == 0.25
    assert e["rumeur"] == 0.3
    assert e["confiance"] == 0.6
    assert e["contagion"] == 2 and e["cumul"] == 2


def test_politique_fermeture_devient_mesures():
    evts = adapter({"type": "policy.fermeture", "habitant": "Monde",
                    "agent_id": "monde", "lieux": ["Marché", "École"],
                    "tour": 6})
    assert [e["type"] for e in evts] == ["mesure", "mesure"]
    assert [e["lieu"] for e in evts] == ["Marché", "École"]
    assert all(e["action"] == "fermeture" for e in evts)


def test_indicateurs_transportent_llm_et_temporel():
    evts = adapter({"type": "indicator.emergence", "habitant": "Monde",
                    "agent_id": "monde", "S": 1, "I": 0, "R": 0,
                    "E": 0.0, "confiance": 0.5,
                    "llm": {"appels": 3, "tokens_entree": 10,
                            "tokens_sortie": 5, "ms": [12, 18]},
                    "temporel": {"soumis": 4, "appliques": 4}})
    assert evts[0]["llm"]["appels"] == 3
    assert evts[0]["temporel"]["soumis"] == 4


def test_evenement_inconnu_ignore():
    assert adapter({"type": "dispensary.bulletin", "tour": 1}) == []


def test_conversation_place_locuteur_et_auditeur_comme_le_front():
    e = adapter({"type": "agent.conversation", "habitant": "Ilse",
                 "agent_id": "corvale-004", "avec": "Oren",
                 "avec_id": "corvale-001", "texte": "Bonjour Oren.",
                 "reponse": "Bonjour Ilse.", "lieu": "Marché",
                 "tour": 7})[0]
    assert e["type"] == "conversation"
    assert (e["habitant"], e["agent_id"]) == ("Oren", "corvale-001")
    assert (e["avec"], e["interlocuteur_id"]) == ("Ilse", "corvale-004")
    assert (e["texte"], e["reponse"]) == ("Bonjour Oren.", "Bonjour Ilse.")
