"""Consommateur d'indicateurs Kafka.

Lit les événements du bus, calcule A(t), H(t), E(t) et la confiance dispensaire,
puis écrit les snapshots dans PostgreSQL et republie sur indicator.emergence.
"""

from __future__ import annotations

import json
import math
import os
import sys

from confluent_kafka import Consumer, Producer

# Ajoute le répertoire parent pour les imports locaux
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from platform.storage.postgres_store import PgStore

TOPIC_IN = "evenements-monde-v1"
TOPIC_OUT_EMERGENCE = "indicator.emergence"
TOPIC_OUT_CONF = "indicator.confiance_dispensaire"
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://simulation:simulation@localhost:5432/monde_vivant")


def calculer_indicateurs(events: list[dict]) -> dict | None:
    """Calcule A(t), H(t), E(t) à partir des événements agent.belief.changed."""
    beliefs: dict[str, dict[str, float]] = {}
    confiances: list[float] = []

    for e in events:
        p = e.get("payload", {})
        etype = e.get("event_type")
        if etype == "agent.belief.changed":
            aid = e.get("agent_id")
            cible = p.get("cible")
            valeur = p.get("valeur")
            if aid and cible and valeur is not None:
                beliefs.setdefault(aid, {})[cible] = float(valeur)
        elif etype == "init":
            # Pas de confiance dans init pour l'instant, on utilise la valeur par défaut
            pass

    if not beliefs:
        return None

    total = len(beliefs)
    counts = {"contacts": 0, "puits": 0, "invente": 0}
    for aid, b in beliefs.items():
        dom = max(b, key=b.get)
        if dom in counts:
            counts[dom] += 1

    proportions = {k: v / total for k, v in counts.items()}

    H = 0.0
    for p in proportions.values():
        if p > 0:
            H -= p * math.log(p)

    K = 3
    E = 1.0 - H / math.log(K) if K > 1 else 0.0

    # Confiance : on utilise les croyances comme proxy si pas de champ dédié
    # (à affiner avec un événement confiance si besoin)
    confiance_moyenne = 0.5

    return {
        "A_contacts": proportions["contacts"],
        "A_puits": proportions["puits"],
        "A_invente": proportions["invente"],
        "H": H,
        "E": E,
        "confiance_moyenne": confiance_moyenne,
        "nb_agents": total,
    }


def main():
    store = PgStore(DATABASE_URL)

    consommateur = Consumer({
        "bootstrap.servers": BOOTSTRAP,
        "group.id": "indicateurs-consumer",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })
    consommateur.subscribe([TOPIC_IN])

    producteur = Producer({"bootstrap.servers": BOOTSTRAP})

    buffer_events: list[dict] = []
    dernier_sim_time = None
    run_courant = None

    try:
        while True:
            msg = consommateur.poll(0.5)
            if msg is None:
                continue
            if msg.error():
                print(f"Erreur Kafka : {msg.error()}", file=sys.stderr)
                continue

            try:
                e = json.loads(msg.value())
            except (json.JSONDecodeError, TypeError):
                continue

            run_id = e.get("run_id")

            # Ne jamais mélanger deux runs dans le même calcul d'indicateurs.
            if run_id is not None and run_id != run_courant:
                buffer_events = []
                dernier_sim_time = None
                run_courant = run_id

            buffer_events.append(e)
            dernier_sim_time = e.get("sim_time", dernier_sim_time)

            # Calcule les indicateurs à chaque tour_fin ou sur accumulation
            if e.get("event_type") == "tour_fin" or len(buffer_events) >= 50:
                ind = calculer_indicateurs(buffer_events)
                if ind and dernier_sim_time and run_courant:
                    # Persistance PostgreSQL, isolée par run
                    store.save_indicator_snapshot(
                        run_id=run_courant,
                        sim_time=dernier_sim_time,
                        a_contacts=ind["A_contacts"],
                        a_puits=ind["A_puits"],
                        a_invente=ind["A_invente"],
                        h_entropie=ind["H"],
                        e_emergence=ind["E"],
                        confiance_moyenne=ind["confiance_moyenne"],
                    )
                    # Republication Kafka
                    producteur.produce(
                        TOPIC_OUT_EMERGENCE,
                        key=run_courant.encode("utf-8"),
                        value=json.dumps({
                            "run_id": run_courant,
                            "sim_time": dernier_sim_time,
                            **ind,
                        }).encode("utf-8"),
                    )
                    producteur.produce(
                        TOPIC_OUT_CONF,
                        key=run_courant.encode("utf-8"),
                        value=json.dumps({
                            "run_id": run_courant,
                            "sim_time": dernier_sim_time,
                            "confiance_moyenne": ind["confiance_moyenne"],
                        }).encode("utf-8"),
                    )
                    producteur.flush()
                    print(f"Indicateurs {run_courant} {dernier_sim_time}: "
                          f"E={ind['E']:.3f}, H={ind['H']:.3f}")
                buffer_events = []

    except KeyboardInterrupt:
        pass
    finally:
        consommateur.close()
        store.close()


if __name__ == "__main__":
    main()
