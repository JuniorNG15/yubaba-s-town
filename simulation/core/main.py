"""Point d'entrée principal de la simulation.

Lie : monde épidémique (5 états), stockage PostgreSQL+pgvector, routeur S1/S2,
Kafka (sujets versionnés), indicateurs d'émergence.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulation.core.horloge import SimTime
from simulation.core.monde import Monde, creer_habitant
from platform.storage.postgres_store import PgStore
from simulation.core.sobriete import CarbonTrackerRun, demarrer_metrics, get_metrics


def charger_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def creer_habitants_depuis_config(config: dict) -> list:
    """Crée la liste des habitants depuis la config (population paramétrable)."""
    profils = config.get("profils", [])
    if not profils:
        # Profils par défaut (7 agents)
        profils = [
            dict(nom="Mara", role="soignante", quartier="haut", confiance=0.9,
                 croyance_puits=0.2, croyance_contact=0.8, croyance_invente=0.0,
                 seuil=1.0, habituels=["Dispensaire", "Marché"],
                 budget_appels_s2=5, model_tier="1B",
                 position=(0.0, 60.0), zone="peripherie"),
            dict(nom="Tomas", role="commerçant", quartier="bas", confiance=0.5,
                 croyance_puits=0.5, croyance_contact=0.3, croyance_invente=0.2,
                 seuil=0.8, habituels=["Marché", "Puits"],
                 budget_appels_s2=5, model_tier="1B",
                 position=(-40.0, 0.0), zone="centre"),
            dict(nom="Ilse", role="parent", quartier="bas", confiance=0.6,
                 croyance_puits=0.7, croyance_contact=0.5, croyance_invente=0.3,
                 seuil=0.3, habituels=["École", "Marché", "Puits"],
                 budget_appels_s2=3, model_tier="7B",
                 position=(0.0, 0.0), zone="centre"),
            dict(nom="Bram", role="sceptique", quartier="bas", confiance=0.2,
                 croyance_puits=0.3, croyance_contact=0.1, croyance_invente=0.4,
                 seuil=0.9, habituels=["Atelier", "Marché", "Puits"],
                 budget_appels_s2=2, model_tier="1B",
                 position=(40.0, 0.0), zone="centre"),
            dict(nom="Noa", role="personne âgée", quartier="haut", confiance=0.8,
                 croyance_puits=0.4, croyance_contact=0.6, croyance_invente=0.1,
                 seuil=0.2, habituels=["Marché", "Dispensaire", "Puits"],
                 budget_appels_s2=3, model_tier="1B",
                 position=(0.0, -60.0), zone="peripherie"),
            dict(nom="Oren", role="ouvrier", quartier="bas", confiance=0.45,
                 croyance_puits=0.55, croyance_contact=0.3, croyance_invente=0.2,
                 seuil=0.8, habituels=["Atelier", "Marché"],
                 budget_appels_s2=2, model_tier="1B",
                 position=(20.0, -20.0), zone="centre"),
            dict(nom="Silan", role="ouvrier", quartier="bas", confiance=0.45,
                 croyance_puits=0.55, croyance_contact=0.3, croyance_invente=0.2,
                 seuil=0.8, habituels=["Atelier", "Marché"],
                 budget_appels_s2=2, model_tier="1B",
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
        )
        habitants.append(h)
    return habitants


def main():
    parser = argparse.ArgumentParser(description="Simulation Mondes Vivants — Fièvre Grise")
    parser.add_argument("--config", default="config/demo.json")
    parser.add_argument("--tours", type=int, default=None)
    parser.add_argument("--mode", choices=["sync", "async"], default="sync")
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

    dsn = args.dsn or os.environ.get("DATABASE_URL",
                                      "postgresql://simulation:simulation@localhost:5432/monde_vivant")

    store = PgStore(dsn)

    habitants = creer_habitants_depuis_config(config)

    monde = Monde(
        habitants=habitants,
        beta=beta,
        gamma=gamma,
        graine=graine,
        delai_bulletin=delai_bulletin,
        infectes_initiaux=infectes_initiaux,
    )

    # ID de run pour traçabilité
    run_id = f"run-{graine}-{int(time.monotonic())}"

    # Initialisation des métriques de sobriété
    metrics = demarrer_metrics(
        run_id=run_id,
        nb_tours=tours,
        nb_agents=len(habitants),
        mode=args.mode,
    )

    # Événements init
    for e in monde.evts_init():
        store.save_event(
            event_type=e.get("type", "init"),
            agent_id=e.get("agent_id"),
            sim_time=e.get("sim_time", "J0 · 00:00"),
            payload=e,
        )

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
                store.save_event(
                    event_type=e.get("type", "inconnu"),
                    agent_id=e.get("agent_id"),
                    sim_time=e.get("sim_time", monde.sim_time_str),
                    payload=e,
                )
            if tour % 5 == 0 or tour == tours:
                sir = monde.compter()
                print(f"Tour {tour} ({monde.sim_time_str}): SIR={sir}, "
                      f"appels_S1={monde.stats['appels_s1']}, "
                      f"appels_S2={monde.stats['appels_s2']}, "
                      f"replis_S2={monde.stats['replis_s2']}, "
                      f"Laya={monde.stats['appels_laya']}, "
                      f"replis_Laya={monde.stats['replis_laya']}")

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
    print("\n=== Rapport de sobriété ===")
    for k, v in rapport.items():
        print(f"  {k}: {v}")

    store.close()
    print(f"Simulation terminée. Final SIR: {monde.compter()}")


if __name__ == "__main__":
    main()
