import json
import argparse
import re
import math
import sys
from pathlib import Path
from uuid import uuid4
import time

from confluent_kafka import Producer

from temps import MondeTemporel
from stockage import Store
from contrat import envelopper
from indicateurs import indicateurs
from monde_unifie import DEMENTI

TOPIC = "evenements-monde-v1"
SERVEUR = "localhost:9092"
N_TOURS = 40

POLITIQUES = {
    "aucune": {"mesures": ()},
    "ecole2": {"mesures": ("École",), "seuil_fermeture": 2},
    "marche3": {"mesures": ("Marché",), "seuil_fermeture": 3},
    "marche2": {"mesures": ("Marché",), "seuil_fermeture": 2},
    "marche1": {"mesures": ("Marché",), "seuil_fermeture": 1},
    "ecole_marche2": {"mesures": ("École", "Marché"), "seuil_fermeture": 2},
}


def main():
    parser = argparse.ArgumentParser(description="Simulation yubaba's-town")
    parser.add_argument("--config", default="config/demo.json")
    parser.add_argument("--topic", default=TOPIC)
    parser.add_argument("--bootstrap", default=SERVEUR)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--pause", type=float, default=None)
    parser.add_argument("--db", default="data/corvale.sqlite")
    parser.add_argument("--delai-livraison", type=int, default=10,
                        help="Délai maximal de livraison Kafka en secondes")
    args = parser.parse_args()
    if not 1 <= args.delai_livraison <= 300:
        parser.error("delai-livraison doit être compris entre 1 et 300")
    with open(args.config, encoding="utf-8") as f:
        config = json.load(f)
    tours = config.pop("tours", N_TOURS)
    tour_dementi = config.pop("tour_dementi", None)
    pause = config.pop("pause", 0.15) if args.pause is None else args.pause
    config.pop("pause", None)
    if type(tours) is not int or tours < 1 or not math.isfinite(pause) or pause < 0:
        parser.error("tours >= 1 et pause >= 0 requis")
    if tour_dementi is not None and (type(tour_dementi) is not int or not 1 <= tour_dementi <= tours):
        parser.error("tour_dementi doit être un entier compris entre 1 et tours")
    nom_politique = config.pop("politique", "marche2")
    if nom_politique not in POLITIQUES:
        print("Politique inconnue :", nom_politique, "- choix :", ", ".join(POLITIQUES))
        raise SystemExit(2)
    mode_sanitaire = config.pop("mode_sanitaire", "historique")
    if mode_sanitaire != "etendu":
        if config.pop("objectif_tomas", False):
            parser.error("L’objectif de Tomas requiert le mode sanitaire étendu")
    routeur_laya = config.pop("routeur_laya", False)
    rag_routage = config.pop("rag_routage", "aucun")
    if mode_sanitaire not in ("historique", "etendu"):
        parser.error("mode_sanitaire doit être historique ou etendu")
    if routeur_laya:
        if mode_sanitaire != "historique":
            parser.error("Le parcours Laya utilise le modèle sanitaire historique")
        sys.path.append(str(Path(__file__).resolve().parents[1]))
        from monde_laya import MondeLaya
        monde = MondeLaya(rag_routage=rag_routage, conseil=POLITIQUES[nom_politique], **config)
    elif mode_sanitaire == "etendu":
        if (config.get("mode", "synchrone") != "synchrone" or config.get("strategie", "regles") != "regles"
                or config.get("rag") or "demonstration_sociale" in config
                or (config.get("mode_social") != "social_v2"
                    and any(v != "regles" for v in config.get("affectations", {}).values()))):
            parser.error("Santé étendue requiert Règles synchrones sans RAG ni démonstration prédéfinie")
        sys.path.append(str(Path(__file__).resolve().parents[1]))
        from monde_sanitaire import MondeSanitaire
        monde = MondeSanitaire(conseil=POLITIQUES[nom_politique], **config)
    else:
        monde = MondeTemporel(conseil=POLITIQUES[nom_politique], **config)
    run_id = args.run_id or str(uuid4())
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", run_id) is None:
        parser.error("run-id : lettres, chiffres, points, tirets, 100 caractères maximum")
    producteur = Producer({"bootstrap.servers": args.bootstrap, "enable.idempotence": True,
                           "message.timeout.ms": args.delai_livraison * 1000})
    metadata = producteur.list_topics(args.topic, timeout=10)
    topic_meta = metadata.topics.get(args.topic)
    if topic_meta is None or topic_meta.error or len(topic_meta.partitions) != 1:
        raise RuntimeError("Le topic doit exister et posséder exactement une partition")
    erreurs = []
    compte = {}
    sequence = 0
    repertoire = Path("data/runs") / run_id
    repertoire.mkdir(parents=True, exist_ok=True)
    if (repertoire / "events.jsonl").exists():
        raise ValueError("Ce run existe déjà : choisir un nouvel identifiant pour ne pas écraser ses données")
    config_run = dict(config, tours=tours, pause=pause, politique=nom_politique)
    if mode_sanitaire == "etendu":
        config_run["mode_sanitaire"] = mode_sanitaire
    if routeur_laya:
        config_run.update(routeur_laya=True, rag_routage=rag_routage,
                          modeles_routage=monde.modeles, budget_s2_par_jour=monde.BUDGET_S2)
    if tour_dementi is not None:
        config_run["tour_dementi"] = tour_dementi
    (repertoire / "config.json").write_text(json.dumps(config_run, ensure_ascii=False,
        indent=2), encoding="utf-8")
    journal = (repertoire / "events.jsonl").open("w", encoding="utf-8")
    store = Store(args.db)
    store.commencer_run(run_id, dict(config_run, affectations_effectives=monde.affectations))
    debut = time.monotonic()
    injections_vues = set()

    def rapport(err, msg):
        if err is not None:
            erreurs.append(str(err))

    def envoyer(e):
        nonlocal sequence
        e = dict(e)
        if "agent_id" not in e:
            e["agent_id"] = next((h.id for h in monde.habitants if h.nom == e["habitant"]), e["habitant"])
        e = envelopper(e, run_id, sequence)
        sequence += 1
        texte = json.dumps(e, ensure_ascii=False, allow_nan=False)
        store.enregistrer(e)
        producteur.produce(args.topic, key=run_id, partition=0, value=texte.encode("utf-8"), callback=rapport)
        producteur.poll(0)
        journal.write(texte + "\n")
        compte[e["type"]] = compte.get(e["type"], 0) + 1

    def terminer_tour():
        mesures = dict(indicateurs(monde), temps_reel=time.monotonic()-debut,
                       llm=monde.stats, temporel=monde.stats_temps)
        if mode_sanitaire == "etendu":
            mesures["sante_detaillee"] = monde.compte_sanitaire()
            mesures["contagion"] = mesures["sante_detaillee"]["Ia"] + mesures["sante_detaillee"]["Is"]
        envoyer(dict(tour=monde.tour, habitant="Monde", type="indicateurs", **mesures))
        envoyer(dict(tour=monde.tour, habitant="Monde", type="tour_fin"))
        restants = producteur.flush(args.delai_livraison + 2)
        journal.flush()
        if restants or erreurs:
            raise RuntimeError(f"Livraison Kafka échouée : {restants} en attente, {erreurs}")
        temporaire = repertoire / "progress.tmp"
        temporaire.write_text(json.dumps(dict(run_id=run_id, tour=monde.tour, tours=tours,
                                             mesures=mesures), ensure_ascii=False), encoding="utf-8")
        # Windows peut bloquer brièvement le remplacement pendant la lecture par l’API.
        for essai in range(6):
            try:
                temporaire.replace(repertoire / "progress.json")
                break
            except PermissionError:
                if essai == 5:
                    raise
                time.sleep(0.02 * (essai + 1))

    def recevoir_injections():
        for chemin in sorted((repertoire / "inbox").glob("*.json")):
            if chemin.name in injections_vues:
                continue
            try:
                d = json.loads(chemin.read_text(encoding="utf-8"))
                monde.injecter(d["contenu"], cible=d["cible"], valeur=d["valeur"],
                               source=d.get("source", "Utilisateur"), identifiant=chemin.stem)
            except (ValueError, KeyError, TypeError) as exc:
                envoyer(dict(tour=monde.tour, habitant="Monde", type="erreur_technique",
                             composant="injection", detail=str(exc)))
            injections_vues.add(chemin.name)

    try:
        for h in monde.habitants:
            envoyer({"tour": 0, "habitant": h.nom, "type": "init", "lieu": h.lieu, "etat": h.etat,
                     "role": h.role, "quartier": h.quartier, "confiance": h.confiance,
                     "croyance_puits": h.croyance_puits, "croyance_contact": h.croyance_contact,
                     "agent_id": h.id, **monde.metadonnees_decision(h),
                     **(monde.etat_detaille(h) if mode_sanitaire == "etendu" else {})})
        terminer_tour()
        for tour in range(1, tours + 1):
            if (repertoire / "stop.request").exists():
                break
            recevoir_injections()
            if tour == tour_dementi:
                monde.injecter(DEMENTI, cible="puits", valeur=0, source="Dispensaire",
                               identifiant=f"dementi-{tour}")
            for e in monde.avancer():
                envoyer(e)
            terminer_tour()
            time.sleep(pause)
        monde.close()
        bilan = dict(tour=monde.tour, habitant="Monde", type="run_fin", comptes=monde.compter(),
                     sir=monde.compter(), compteurs=compte.copy(), llm=monde.stats,
                     temporel=monde.stats_temps)
        if mode_sanitaire == "etendu":
            bilan["sante_detaillee"] = monde.compte_sanitaire()
        if monde.economie_fermetures:
            bilan["manque_a_gagner_total"] = sum(monde.manque_a_gagner.values())
        envoyer(bilan)
        if producteur.flush(args.delai_livraison + 2) or erreurs:
            raise RuntimeError("Fin du run non livrée")
    finally:
        journal.close()
        store.close()
        monde.close()
    print(f"Run : {run_id} ; politique : {nom_politique}")
    print("Événements publiés :", compte)
    print("Erreurs de livraison :", len(erreurs))
    print("Résultat final :", monde.compter())


if __name__ == "__main__":
    main()
