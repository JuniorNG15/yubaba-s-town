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
import uuid
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))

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
    profils = list(config.get("profils", []))
    archi = config.get("archi", "routeur")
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

    # Population demandée sans profils détaillés : on clone les profils connus.
    nombre_agents = config.get("nombre_agents")
    if nombre_agents and profils:
        base = list(profils)
        profils = [
            dict(base[i % len(base)],
                 nom=(base[i % len(base)]["nom"] if i < len(base) else f"Habitant {i + 1}"),
                 id=f"corvale-{i + 1:03d}")
            for i in range(nombre_agents)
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
            decision=p.get("decision"),
            archi=archi,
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
    parser.add_argument("--sans-postgres", action="store_true",
                        help="Desactive le stockage PostgreSQL (si indisponible)")
    parser.add_argument("--dsn", default=None,
                        help="Décalage : postgresql://user:pass@host:5432/db")
    parser.add_argument("--dossier-run", default=None,
                        help="Dossier du run (progress.json, stop.request, inbox/)")
    args = parser.parse_args()

    config = charger_config(args.config)
    # Variables d'environnement historiques (docker-compose) en repli.
    if "nombre_agents" not in config:
        try:
            config["nombre_agents"] = int(os.environ.get("AGENT_COUNT", "0")) or None
        except ValueError:
            config["nombre_agents"] = None
        if config["nombre_agents"] is None:
            del config["nombre_agents"]
    if "mode" not in config and os.environ.get("SIMULATION_MODE") in ("sync", "async"):
        config["mode"] = ("asynchrone" if os.environ["SIMULATION_MODE"] == "async"
                          else "synchrone")
    tours = args.tours or config.get("tours", 40)
    pause = float(config.get("pause", 0.0) or 0.0)
    graine = config.get("graine", 42)
    beta = config.get("beta", 0.15)
    gamma = config.get("gamma", 0.1)
    delai_bulletin = config.get("delai_bulletin", 2)
    infectes_initiaux = config.get("infectes_initiaux", ["Oren", "Silan"])

    config_llm = config.get("llm", {})
    config_conversations = config.get("conversations", {})
    conversations_actives = bool(config_conversations.get("actif", False))
    mode_conversation = str(config_conversations.get("mode", "llm"))
    if mode_conversation not in ("llm", "local"):
        mode_conversation = "llm"
    llm_decisions_actif = bool(config_llm.get("actif", False))

    dsn = args.dsn or os.environ.get("DATABASE_URL",
                                      "postgresql://simulation:simulation@localhost:5432/monde_vivant")

    # ID de run pour traçabilité : chaque exécution a son propre run_id
    run_id = args.run_id or f"run-{graine}-{uuid.uuid4().hex[:12]}"
    dossier_run = Path(args.dossier_run) if args.dossier_run else RACINE / "data/runs" / run_id
    dossier_run.mkdir(parents=True, exist_ok=True)
    boite = dossier_run / "inbox"
    boite.mkdir(parents=True, exist_ok=True)
    arret = dossier_run / "stop.request"
    progress_path = dossier_run / "progress.json"

    def ecrire_progress(status: str, tour: int = 0) -> None:
        """Écrit la progression publique par remplacement atomique."""
        valeur = {
            "status": status,
            "tour": int(tour),
            "tours": int(tours),
            "agents": len(habitants),
            "progression": min(1.0, tour / tours) if tours else 0.0,
            "elapsed": round(time.monotonic() - demarre, 3),
        }
        temporaire = progress_path.with_suffix(".tmp")
        temporaire.write_text(json.dumps(valeur, allow_nan=False), encoding="utf-8")
        temporaire.replace(progress_path)

    demarre = time.monotonic()

    # Stockage PostgreSQL : facultatif si l'API tourne sans Docker.
    store = None
    if not args.sans_postgres:
        try:
            store = PgStore(dsn)
        except Exception as exc:
            print(f"PostgreSQL indisponible, poursuite sans stockage : {exc}", file=sys.stderr)

    # Client Ollama partagé : conversations libres et, si activé, décisions S1/S2.
    llm_client = None
    if llm_decisions_actif or (conversations_actives and mode_conversation != "local"):
        llm_client = ClientOllama(
            url=config_llm.get("url"),
            modele_defaut=config_llm.get("modele_defaut"),
        )

    mode_monde = config.get("mode")
    if mode_monde not in ("synchrone", "asynchrone"):
        mode_monde = "asynchrone" if args.mode == "async" else "synchrone"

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
        modele_conversation=config_conversations.get("modele", "qwen2.5:1.5b-instruct"),
        temperature_conversation=config_conversations.get("temperature", 0.7),
        conversations_max_par_tour=config_conversations.get("max_par_tour"),
        mode_conversation=mode_conversation,
        store=store,
        run_id=run_id,
        rag=bool(config.get("rag", True)),
        archi=config.get("archi", "routeur"),
        mode=mode_monde,
        politique=config.get("politique"),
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
        if e.get("type") == "indicator.emergence":
            e = dict(e, llm=monde.bloc_llm(), temporel=monde.bloc_temporel())
        env = envelopper(e, run_id, sequence)
        sequence += 1
        if store is not None:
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

    def recevoir_injections() -> None:
        """Lit inbox/*.json et programme chaque injection pour le tour suivant."""
        for chemin in sorted(boite.glob("*.json")):
            try:
                contenu = json.loads(chemin.read_text(encoding="utf-8"))
                monde.injecter(
                    contenu["contenu"],
                    cible=contenu.get("cible", "tous"),
                    valeur=contenu.get("valeur"),
                    source=contenu.get("source", "api"),
                )
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print(f"Injection ignorée {chemin.name}: {exc}", file=sys.stderr)
            finally:
                try:
                    chemin.unlink()
                except OSError:
                    pass

    ecrire_progress("starting")
    # Événements init
    for e in monde.evts_init():
        emettre(e)
    emettre({
        "tour": 0,
        "habitant": "Monde",
        "agent_id": "monde",
        "type": "run_demarre",
        "sim_time": monde.sim_time_str,
    })

    print(f"Démarrage simulation : {len(habitants)} agents, {tours} tours, mode={args.mode}")

    # Run enveloppé par CodeCarbon
    with CarbonTrackerRun(
        run_id=run_id,
        nb_tours=tours,
        nb_agents=len(habitants),
        mode=args.mode,
    ) as tracker_run:
        termine = False
        for tour in range(1, tours + 1):
            if arret.exists():
                print(f"Arrêt demandé avant le tour {tour}")
                break
            recevoir_injections()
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
            ecrire_progress("stopping" if arret.exists() else "running", tour)
            if pause > 0 and tour < tours and not arret.exists():
                time.sleep(pause)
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
        else:
            termine = True
        comptes_fin = monde.compter()
        sir_fin = {
            "S": comptes_fin.get("S", 0) + comptes_fin.get("E", 0),
            "I": (comptes_fin.get("Ia", 0) + comptes_fin.get("Is", 0)
                  + comptes_fin.get("D", 0)),
            "R": comptes_fin.get("R", 0),
        }
        emettre({
            "tour": monde.tour,
            "habitant": "Monde",
            "agent_id": "monde",
            "type": "run_fin",
            "termine": termine,
            "SIR": sir_fin,
            "llm": monde.bloc_llm(),
            "temporel": monde.bloc_temporel(),
            "sim_time": monde.sim_time_str,
        })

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
    if store is not None:
        store.save_run_metrics(run_id, rapport)
        store.close()

    ecrire_progress("finished", monde.tour)
    print(f"Simulation terminée ({run_id}). Final SIR: {monde.compter()}")


if __name__ == "__main__":
    main()
