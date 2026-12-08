"""Tests d'intégration — socle stockage/transport (Phase 0).

Vérifie sans PostgreSQL ni broker réel :
- l'enveloppe contractuelle accepte les événements réels de ``monde`` ;
- la publication Kafka transmet l'enveloppe v1 telle quelle ;
- le calcul d'indicateurs lit les enveloppes et reste isolé par run ;
- le schéma et les signatures de ``PgStore`` portent bien ``run_id``.
"""

import inspect
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.contrat import envelopper
from platform.kafka.publication import TOPIC_DEFAUT, PublicationKafka
from platform.indicators.consumer import calculer_indicateurs
from platform.storage.postgres_store import SCHEMA_SQL, PgStore


class _FauxProducteur:
    def __init__(self):
        self.messages = []
        self.flushed = 0

    def produce(self, topic, key=None, value=None):
        self.messages.append({"topic": topic, "key": key, "value": value})

    def flush(self, timeout=None):
        self.flushed += 1
        return 0


def _evenement_reel(tour=3, agent_id="corvale-001", type_="decision"):
    return {
        "tour": tour,
        "habitant": "Mara",
        "agent_id": agent_id,
        "type": type_,
        "choix": "Marché",
        "regle": "R_routine",
        "sim_time": "J0 · 14:00",
    }


def test_enveloppe_accepte_un_evenement_reel():
    env = envelopper(_evenement_reel(), "run-test", 7)
    assert env["schema_version"] == 1
    assert env["run_id"] == "run-test"
    assert env["sequence"] == 7
    assert env["event_type"] == "decision"
    assert env["agent_id"] == "corvale-001"
    assert env["payload"]["tour"] == 3
    # Les champs réservés ne doivent pas se retrouver dans le payload.
    assert "agent_id" not in env["payload"]
    assert "sim_time" not in env["payload"]


def test_enveloppe_refuse_toujours_type_incoherent():
    e = _evenement_reel()
    e["event_type"] = "autre"
    try:
        envelopper(e, "run-test", 0)
        raise AssertionError("event_type contradictoire aurait dû être refusé")
    except ValueError:
        pass


def test_publication_transmet_l_enveloppe():
    faux = _FauxProducteur()
    publication = PublicationKafka(bootstrap="inutile", producer=faux)
    env = envelopper(_evenement_reel(), "run-42", 3)
    publication.publier(env)
    assert len(faux.messages) == 1
    message = faux.messages[0]
    assert message["topic"] == TOPIC_DEFAUT
    assert message["key"] == b"run-42"
    assert json.loads(message["value"]) == env


def test_publication_refuse_une_enveloppe_invalide():
    publication = PublicationKafka(bootstrap="inutile", producer=_FauxProducteur())
    try:
        publication.publier({"event_type": "x"})
        raise AssertionError("enveloppe incomplète aurait dû être refusée")
    except ValueError:
        pass


def test_consumer_calcule_depuis_les_enveloppes():
    envs = [
        envelopper({"type": "agent.belief.changed", "agent_id": "a1", "tour": 1,
                    "cible": "contacts", "valeur": 0.9, "sim_time": "J1 · 08:00"},
                   "run-1", 0),
        envelopper({"type": "agent.belief.changed", "agent_id": "a2", "tour": 1,
                    "cible": "contacts", "valeur": 0.7, "sim_time": "J1 · 08:00"},
                   "run-1", 1),
        envelopper({"type": "agent.belief.changed", "agent_id": "a3", "tour": 1,
                    "cible": "puits", "valeur": 0.8, "sim_time": "J1 · 08:00"},
                   "run-1", 2),
    ]
    ind = calculer_indicateurs(envs)
    assert ind is not None
    assert ind["nb_agents"] == 3
    assert abs(ind["A_contacts"] - 2 / 3) < 1e-9
    assert abs(ind["A_puits"] - 1 / 3) < 1e-9
    assert ind["A_invente"] == 0.0


def test_schema_porte_run_id_partout():
    for table in ("agent_memory", "agent_beliefs", "event_log",
                  "indicator_snapshots", "run_metrics"):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in SCHEMA_SQL
    # Les quatre tables d'état + les migrations doivent mentionner run_id.
    assert SCHEMA_SQL.count("run_id TEXT NOT NULL") >= 5
    assert "PRIMARY KEY (run_id, agent_id)" in SCHEMA_SQL
    assert "schema_version INTEGER" in SCHEMA_SQL


def test_signatures_pgstore_portent_run_id():
    for nom in ("save_event", "save_memory", "retrieve_memory", "upsert_beliefs",
                "get_collective_beliefs", "save_indicator_snapshot", "save_run_metrics"):
        params = inspect.signature(getattr(PgStore, nom)).parameters
        assert "run_id" in params, f"{nom} doit accepter run_id"
    assert inspect.signature(PgStore.save_event).parameters["schema_version"].default == 1


if __name__ == "__main__":
    fonctions = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fonction in fonctions:
        fonction()
        print(f"OK {fonction.__name__}")
    print(f"\n{len(fonctions)} tests Phase 0 réussis")
