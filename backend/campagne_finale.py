"""Exécute les six conditions de la campagne finale pour une graine."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import subprocess
import sys
import time
from uuid import uuid4

from affectations import CHOIX_DECISION, id_habitant
from evaluation_llm import ROOT, analyser
from experiences import ecrire_csv
from monde_unifie import DEMENTI
from rejeu import charger
from validation_llm import api

TOURS = 30
TOUR_DEMENTI = 20
MODELES = (CHOIX_DECISION[2], CHOIX_DECISION[1])


def empreinte(chemin):
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def ecrire_json(chemin, contenu):
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_text(json.dumps(contenu, ensure_ascii=False, indent=2, allow_nan=False),
                          encoding="utf-8")
    temporaire.replace(chemin)


def configuration(graine, decideur, rag):
    return dict(strategie="regles", agents_llm=["Ilse"], rag=rag, mode="synchrone",
                affectations={id_habitant(3): decideur}, tracer_llm=True,
                nombre_agents=7, graine=graine, tours=TOURS, tour_dementi=TOUR_DEMENTI,
                pause=0, beta=.25, gamma=.1, delai_bulletin=2, politique="marche2",
                llm_timeout=120, llm_reessai_tours=5, delai_decision=125)


def verifier_run(run_id, config, decideur):
    events = charger(ROOT / "data/corvale.sqlite", run_id)
    journal = ROOT / "data/runs" / run_id / "events.jsonl"
    lignes = [json.loads(ligne) for ligne in journal.read_text(encoding="utf-8").splitlines()]
    if events != lignes:
        raise ValueError("SQLite et JSONL divergent")
    injections = [e for e in events if e["event_type"] == "injection"]
    if len(injections) != 1:
        raise ValueError("Un seul démenti attendu")
    injection = injections[0]
    attendu = dict(tour=TOUR_DEMENTI, id=f"dementi-{TOUR_DEMENTI}", contenu=DEMENTI,
                   source="Dispensaire", cible="puits", valeur=0)
    if any(injection.get(cle) != valeur for cle, valeur in attendu.items()):
        raise ValueError("Démenti inattendu")
    resultat = analyser(events, config)
    appels = [e for e in events if e["event_type"] == "appel_llm"]
    if decideur == "regles":
        if appels:
            raise ValueError("Appel LLM en condition à règles")
    elif (not resultat["bilan"]["valides"]
          or any(e["agent_id"] != id_habitant(3) or e["modele"] != decideur
                 or e["trace"]["requete"]["model"] != decideur for e in appels)):
        raise ValueError("Appels LLM absents ou mauvais routage du modèle")
    resultat.update(decideur=decideur, injection=injection["payload"], journal_identique=True)
    annotations = []
    for e in appels:
        trace = e["trace"]
        annotations.append(dict(run_id=run_id, tour=e["sim_time"], habitant=e["habitant"],
                                modele=decideur, rag=config["rag"], documents=json.dumps(e["documents"]),
                                choix=e["resultat"].get("choix", ""),
                                raison=trace.get("raison_integrale", ""),
                                reponse_brute=trace.get("reponse_ollama", {}).get("message", {}).get("content", ""),
                                fidelite_role="", pertinence_documents="", justification_annotation=""))
    return resultat, annotations


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graine", type=int, default=0, choices=range(5))
    parser.add_argument("--reprendre", help="Identifiant d'un pilote interrompu")
    parser.add_argument("--delai-livraison", type=int, default=10, choices=range(1, 301), metavar="1-300")
    args = parser.parse_args(argv)
    if args.reprendre and (not args.reprendre.startswith("finale-")
                           or len(args.reprendre) != 19
                           or any(c not in "0123456789abcdef" for c in args.reprendre[7:])):
        parser.error("Identifiant de reprise invalide")
    identifiant = args.reprendre or "finale-" + uuid4().hex[:12]
    dossier = ROOT / "data/experiences_llm" / identifiant
    destination = dossier / "rapport.json"
    empreintes = {p.name: empreinte(p) for p in sorted((ROOT / "backend").glob("*.py"))}
    rapport = dict(success=False, date=datetime.now(timezone.utc).isoformat(), graine=args.graine,
                   tours=TOURS, tour_dementi=TOUR_DEMENTI, texte_dementi=DEMENTI,
                   sources_sha256=empreintes,
                   corpus_sha256=empreinte(ROOT / "data/corpus.jsonl"), runs=[], dechargements={})
    annotations = []
    termines = set()
    if args.reprendre:
        ancien = json.loads(destination.read_text(encoding="utf-8"))
        fichiers_transport = {"campagne_finale.py", "producteur_monde.py"}
        def moteur(empreintes_sources):
            return {nom: valeur for nom, valeur in empreintes_sources.items()
                    if nom not in fichiers_transport}
        if (ancien["success"] or moteur(ancien["sources_sha256"]) != moteur(empreintes)
                or any(ancien[cle] != rapport[cle] for cle in
                       ("graine", "tours", "tour_dementi", "texte_dementi", "corpus_sha256"))):
            parser.error("Pilote déjà terminé ou protocole de simulation différent")
        ancien.setdefault("reprises", []).append(dict(
            erreur=ancien.pop("error", None), duree_secondes=ancien.get("duree_secondes"),
            sources_sha256=ancien["sources_sha256"], delai_livraison=args.delai_livraison))
        ancien["sources_sha256"] = empreintes
        rapport = ancien
        for run in rapport["runs"]:
            _, lignes = verifier_run(run["run_id"], run["config"], run["decideur"])
            annotations.extend(lignes)
            termines.add((run["decideur"], run["config"]["rag"]))
    else:
        dossier.mkdir(parents=True)
    debut = time.monotonic()
    print(f"RAPPORT {destination}", flush=True)
    ecrire_json(destination, rapport)
    try:
        serveur = api("/api/version")
        installes = {m["name"]: m for m in api("/api/tags")["models"]}
        modeles = {modele: installes[modele] for modele in MODELES}
        if ("ollama" in rapport and rapport["ollama"] != serveur
                or "modeles" in rapport and any(rapport["modeles"][m]["digest"] != modeles[m]["digest"]
                                               for m in MODELES)):
            raise RuntimeError("Version Ollama ou modèle différent à la reprise")
        rapport.update(ollama=serveur, modeles=modeles)
        subprocess.run([sys.executable, "-B", "backend/preparer_kafka.py"], cwd=ROOT,
                       check=True, timeout=45)
        for decideur, etiquette in (("regles", "regles"), (MODELES[0], "3b"), (MODELES[1], "1-5b")):
            if api("/api/ps")["models"]:
                raise RuntimeError("Ollama exécute déjà un modèle")
            try:
                for rag in (False, True):
                    if (decideur, rag) in termines:
                        continue
                    base_id = f"{identifiant}-{etiquette}-rag{int(rag)}-g{args.graine}"
                    run_id = base_id
                    tentative = 1
                    while (dossier / f"{run_id}.json").exists():
                        tentative += 1
                        run_id = f"{base_id}-r{tentative}"
                    config = configuration(args.graine, decideur, rag)
                    chemin = dossier / f"{run_id}.json"
                    ecrire_json(chemin, config)
                    print(f"DEBUT {run_id}", flush=True)
                    with (dossier / f"{run_id}.log").open("w", encoding="utf-8") as log:
                        subprocess.run([sys.executable, "-B", "backend/producteur_monde.py",
                                        "--config", str(chemin), "--run-id", run_id,
                                        "--delai-livraison", str(args.delai_livraison)],
                                       cwd=ROOT, env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                                       stdout=log, stderr=subprocess.STDOUT, check=True,
                                       timeout=TOURS * 135 + 45)
                    resultat, lignes = verifier_run(run_id, config, decideur)
                    rapport["runs"].append(resultat)
                    annotations.extend(lignes)
                    if lignes:
                        ecrire_csv(dossier / "annotations.csv", annotations)
                    ecrire_json(destination, rapport)
                    print(f"FIN {run_id} : {resultat['bilan']['valides']} réponses acceptées", flush=True)
            finally:
                if decideur != "regles":
                    rapport["dechargements"][decideur] = api(
                        "/api/generate", dict(model=decideur, keep_alive=0, stream=False), timeout=30)
        rapport["modeles_charges_fin"] = api("/api/ps")["models"]
        rapport["success"] = len(rapport["runs"]) == 6 and not rapport["modeles_charges_fin"]
    except (Exception, KeyboardInterrupt) as exc:
        rapport["error"] = f"{type(exc).__name__}: {exc}"
        print(rapport["error"], file=sys.stderr, flush=True)
    finally:
        rapport["duree_secondes"] = time.monotonic() - debut
        ecrire_json(destination, rapport)
    print(f"FIN {destination} ; success={rapport['success']}", flush=True)
    return 0 if rapport["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
