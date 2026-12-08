"""Point d'entrée principal de la simulation.

Lie : monde épidémique (5 états), stockage PostgreSQL+pgvector, routeur S1/S2,
Kafka (sujets versionnés), indicateurs d'émergence.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.monde import Monde, creer_habitant
from backend.llm import ClientOllama
from backend.contrat import envelopper
from platform.storage.postgres_store import PgStore
from platform.kafka.publication import PublicationKafka
from simulation.core.sobriete import CarbonTrackerRun, demarrer_metrics


def charger_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def creer_habitants_depuis_config(config: dict, llm_client=None) -> list:
    """Crée la liste des habitants depuis la config (population paramétrable)."""
    profils = config.get("profils", [])
    if not profils:
        # Profils par défaut (7 agents)
        profils = [
            dict(nom="Mara", role="soignante", quartier="haut", confiance=0.9,
                 croyance_puits=0.2, croyance_contact=0.8, croyance_invente=0.0,
                 seuil=1.0, habituels=["Dispensaire", "Marché"],
                 budget_appels_s2=5, model_tier="petit",
                 position=(0.0, 60.0), zone="peripherie"),
            dict(nom="Tomas", role="commerçant", quartier="bas", confiance=0.5,
                 croyance_puits=0.5, croyance_contact=0.3, croyance_invente=0.2,
                 seuil=0.8, habituels=["Marché", "Puits"],
                 budget_appels_s2=5, model_tier="petit",
                 position=(-40.0, 0.0), zone="centre"),
            dict(nom="Ilse", role="parent", quartier="bas", confiance=0.6,
                 croyance_puits=0.7, croyance_contact=0.5, croyance_invente=0.3,
                 seuil=0.3, habituels=["École", "Marché", "Puits"],
                 budget_appels_s2=3, model_tier="grand",
                 position=(0.0, 0.0), zone="centre"),
            dict(nom="Bram", role="sceptique", quartier="bas", confiance=0.2,
                 croyance_puits=0.3, croyance_contact=0.1, croyance_invente=0.4,
                 seuil=0.9, habituels=["Atelier", "Marché", "Puits"],
                 budget_appels_s2=2, model_tier="petit",
                 position=(40.0, 0.0), zone="centre"),
            dict(nom="Noa", role="personne âgée", quartier="haut", confiance=0.8,
                 croyance_puits=0.4, croyance_contact=0.6, croyance_invente=0.1,
                 seuil=0.2, habituels=["Marché", "Dispensaire", "Puits"],
                 budget_appels_s2=3, model_tier="petit",
                 position=(0.0, -60.0), zone="peripherie"),
            dict(nom="Oren", role="ouvrier", quartier="bas", confiance=0.45,
                 croyance_puits=0.55, croyance_contact=0.3, croyance_invente=0.2,
                 seuil=0.8, habituels=["Atelier", "Marché"],
                 budget_appels_s2=2, model_tier="petit",
                 position=(20.0, -20.0), zone="centre"),
            dict(nom="Silan", role="ouvrier", quartier="bas", confiance=0.45,
                 croyance_puits=0.55, croyance_contact=0.3, croyance_invente=0.2,
                 seuil=0.8, habituels=["Atelier", "Marché"],
                 budget_appels_s2=2, model_tier="petit",
                 position=(25.0, -25.0), zone="centre"),
        ]

    habitants = []
    laya_url = config.get("laya_url") or os.environ.get("LAYA_URL")
    for i, p in enumerate(profils):
        h = creer_habitant(
            identifiant=p.get("id", f"corvale-{i+1:03d}"),
            nom=p["nom"],
            role=p["role"],
            quartier=p.get("quartier", "bas"),
            confiance=p.get("confiance", 0.5),
            croyance_puits=p.get("croyance_puits", 0.33),
            croyance_contact=p.get("croyance_contact", 0.33),
            croyance_invente=p.get("croyance_invente", 0.33),
            seuil=p.get("seuil", 0.5),
            habituels=p.get("habituels", ["Marché"]),
            budget_appels_s2=p.get("budget_appels_s2", 5),
            model_tier=p.get("model_tier", "1B"),
            position=tuple(p.get("position", (0.0, 0.0))),
            zone=p.get("zone", "centre"),
            laya_url=laya_url,
            llm_client=llm_client,
        )
        habitants.append(h)
    return habitants


def main():
    parser = argparse.ArgumentParser(description="Simulation Mondes Vivants — Fièvre Grise")
    parser.add_argument("--config", default="config/mondes_vivants.json")
    parser.add_argument("--tours", type=int, default=None)
    parser.add_argument("--mode", choices=["sync", "async"], default="sync")
    parser.add_argument("--run-id", default=None, help="Identifiant de run impose (sinon genere)")
    parser.add_argument("--sans-kafka", action="store_true",
                        help="Desactive la publication Kafka (stockage PostgreSQL seul)")
    parser.add_argument("--dsn", default=None,
                        help="Décalage : postgresql://user:pass@host:5432/db")
    args = parser.parse_args()

    config = charger_config(args.config)
    tours = args.tours or config.get("tours", 40)
    graine = config.get("graine", 42)
    beta = config.get("beta", 0.15)
    gamma = config.get("gamma", 0.1)
    delai_bulletin = config.get("delai_bulletin", 2)
    infectes_initiaux = config.get("infectes_initiaux", ["Oren", "Silan"])

    config_llm = config.get("llm", {})
    config_conversations = config.get("conversations", {})
    conversations_actives = bool(config_conversations.get("actif", False))
    llm_decisions_actif = bool(config_llm.get("actif", False))

    dsn = args.dsn or os.environ.get("DATABASE_URL",
                                      "postgresql://simulation:simulation@localhost:5432/monde_vivant")

    store = PgStore(dsn)

    # Client Ollama partagé : conversations libres et, si activé, décisions S1/S2.
    llm_client = None
    if conversations_actives or llm_decisions_actif:
        llm_client = ClientOllama(
            url=config_llm.get("url"),
            modele_defaut=config_llm.get("modele_defaut"),
        )

    # ID de run pour traçabilité : chaque exécution a son propre run_id
    run_id = args.run_id or f"run-{graine}-{uuid.uuid4().hex[:12]}"

    habitants = creer_habitants_depuis_config(
        config, llm_client=llm_client if llm_decisions_actif else None
    )

    monde = Monde(
        habitants=habitants,
        beta=beta,
        gamma=gamma,
        graine=graine,
        delai_bulletin=delai_bulletin,
        infectes_initiaux=infectes_initiaux,
        llm_client=llm_client if conversations_actives else None,
        conversation_active=conversations_actives,
        modele_conversation=config_conversations.get("modele", "qwen2.5:0.5b-instruct"),
        temperature_conversation=config_conversations.get("temperature", 0.7),
        store=store,
        run_id=run_id,
    )

    # Initialisation des métriques de sobriété
    metrics = demarrer_metrics(
        run_id=run_id,
        nb_tours=tours,
        nb_agents=len(habitants),
        mode=args.mode,
    )

    # Publication Kafka (désactivable pour un run PostgreSQL seul)
    publication = None
    if not args.sans_kafka:
        try:
            publication = PublicationKafka(
                os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
            )
        except Exception as exc:  # producteur indisponible : on continue sans bus
            print(f"Kafka indisponible, poursuite sans publication : {exc}", file=sys.stderr)

    sequence = 0

    def emettre(e: dict) -> dict:
        """Enveloppe, archive et publie un événement ; renvoie l'enveloppe v1."""
        nonlocal sequence
        env = envelopper(e, run_id, sequence)
        sequence += 1
        store.save_event(
            run_id=run_id,
            event_type=env["event_type"],
            agent_id=env["agent_id"],
            sim_time=env["sim_time"],
            payload=e,
            sequence=env["sequence"],
            schema_version=1,
        )
        if publication is not None:
            publication.publier(env)
        return env

    # Événements init
    for e in monde.evts_init():
        emettre(e)

    print(f"Démarrage simulation : {len(habitants)} agents, {tours} tours, mode={args.mode}")

    # Run enveloppé par CodeCarbon
    with CarbonTrackerRun(
        run_id=run_id,
        nb_tours=tours,
        nb_agents=len(habitants),
        mode=args.mode,
    ) as tracker_run:
        for tour in range(1, tours + 1):
            evts = monde.avancer()
            for e in evts:
                emettre(e)
            # Marqueur de fin de tour, attendu par le consommateur d'indicateurs.
            emettre({
                "tour": tour,
                "habitant": "Monde",
                "agent_id": "monde",
                "type": "tour_fin",
                "sim_time": monde.sim_time_str,
            })
            if tour % 5 == 0 or tour == tours:
                sir = monde.compter()
                print(f"Tour {tour} ({monde.sim_time_str}): SIR={sir}, "
                      f"appels_S1={monde.stats['appels_s1']}, "
                      f"appels_S2={monde.stats['appels_s2']}, "
                      f"replis_S2={monde.stats['replis_s2']}, "
                      f"Laya={monde.stats['appels_laya']}, "
                      f"replis_Laya={monde.stats['replis_laya']}, "
                      f"conversations={monde.stats['appels_conversation']}, "
                      f"replis_conv={monde.stats['replis_conversation']}")

    if publication is not None:
        restants = publication.flush()
        if restants:
            print(f"Kafka : {restants} message(s) non confirmé(s)", file=sys.stderr)

    # Récupération des mesures CodeCarbon
    mesure_run = tracker_run.mesure
    mesure_run.appels_s1 = monde.stats["appels_s1"]
    mesure_run.appels_s2 = monde.stats["appels_s2"]
    mesure_run.replis_s2 = monde.stats["replis_s2"]
    mesure_run.tokens_entree_total = monde.stats["tokens_entree"]
    mesure_run.tokens_sortie_total = monde.stats["tokens_sortie"]
    metrics.set_run(mesure_run)

    # Rapport de sobriété
    rapport = metrics.to_dict()
    rapport["appels_conversation"] = monde.stats["appels_conversation"]
    rapport["replis_conversation"] = monde.stats["replis_conversation"]
    rapport["tokens_conversation_entree"] = monde.stats["tokens_conversation_entree"]
    rapport["tokens_conversation_sortie"] = monde.stats["tokens_conversation_sortie"]
    print("\n=== Rapport de sobriété ===")
    for k, v in rapport.items():
        print(f"  {k}: {v}")

    # Persistance du rapport (CodeCarbon et compteurs LLM)
    store.save_run_metrics(run_id, rapport)

    store.close()
    print(f"Simulation terminée ({run_id}). Final SIR: {monde.compter()}")


if __name__ == "__main__":
    main()
