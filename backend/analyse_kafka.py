"""Projette le journal ordonné du direct vers les topics et snapshots d’analyse."""

import argparse
import json
import math
import os
import sys
from collections import Counter
from dataclasses import dataclass, field
from uuid import uuid4

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic

from .contrat import valider

ENTREE = "evenements-monde-v1"
PREFIXE = "yubaba.analytics"
CATEGORIES = {
    "croyance": "beliefs", "confiance": "beliefs",
    "contamination": "health", "guerison": "health", "etat_sanitaire": "health",
    "conversation": "discussions", "discussion_sociale": "discussions",
    "injection": "interventions", "publication": "interventions", "mesure": "interventions",
}


@dataclass
class ProjectionRun:
    prochaine_sequence: int = 0
    croyances: dict = field(default_factory=dict)
    confiance: dict = field(default_factory=dict)
    messages: list = field(default_factory=list)
    mesures_moteur: dict = field(default_factory=dict)

    def recevoir(self, evenement):
        sequence = evenement["sequence"]
        if sequence < self.prochaine_sequence:
            return None
        if sequence != self.prochaine_sequence:
            raise ValueError(f"séquence {sequence}, attendue {self.prochaine_sequence}")
        self.prochaine_sequence += 1
        typ, agent, p = evenement["event_type"], evenement["agent_id"], evenement["payload"]
        if typ == "init":
            self.croyances[agent] = {cle: p["croyance_" + cle] for cle in ("contact", "puits")}
            self.confiance[agent] = p["confiance"]
        elif typ == "croyance":
            self.croyances[agent][p["cible"]] = p["valeur"]
        elif typ == "confiance":
            self.confiance[agent] = p["valeur"]
        elif typ == "indicateurs":
            self.mesures_moteur = {cle: p[cle] for cle in
                                   ("S", "I", "R", "sante_detaillee", "accord", "exactitude") if cle in p}
        if typ in CATEGORIES:
            self.messages.append((CATEGORIES[typ], evenement))
        if typ != "tour_fin":
            return None
        total = len(self.croyances)
        if not total:
            raise ValueError("tour sans initialisation des habitants")
        compte = Counter("contact" if b["contact"] >= b["puits"] else "puits"
                        for b in self.croyances.values())
        proportions = {cle: compte[cle] / total for cle in ("contact", "puits")}
        entropie = -sum(p * math.log(p) for p in proportions.values() if p)
        snapshot = {
            "run_id": evenement["run_id"], "tour": evenement["sim_time"],
            "source_sequence": sequence, "source_event_id": evenement["event_id"],
            "nb_habitants": total, "croyances_dominantes": proportions,
            "entropie": entropie, "emergence": max(0.0, 1 - entropie / math.log(2)),
            "confiance_dispensaire": sum(self.confiance.values()) / total,
            "compteurs": self.mesures_moteur,
        }
        messages, self.messages = self.messages, []
        return snapshot, messages


class StockageAnalyse:
    def __init__(self, dsn, source, prefixe):
        import psycopg2

        self.connexion = psycopg2.connect(dsn, connect_timeout=5)
        self.source = source
        self.prefixe = prefixe
        with self.connexion, self.connexion.cursor() as sql:
            sql.execute("SELECT pg_try_advisory_lock(hashtext(%s), hashtext(%s))", (source, prefixe))
            if not sql.fetchone()[0]:
                raise RuntimeError("Une analyse de ce flux est déjà active")
            sql.execute("""CREATE TABLE IF NOT EXISTS yubaba_analyse_tours (
                 source_topic TEXT NOT NULL, prefixe TEXT NOT NULL, run_id TEXT NOT NULL, tour BIGINT NOT NULL,
                 snapshot JSONB NOT NULL, publie BOOLEAN NOT NULL DEFAULT FALSE,
                 PRIMARY KEY (source_topic, prefixe, run_id, tour)
            )""")

    def a_publier(self, snapshot):
        cle = (self.source, self.prefixe, snapshot["run_id"], snapshot["tour"])
        with self.connexion, self.connexion.cursor() as sql:
            sql.execute("""INSERT INTO yubaba_analyse_tours (source_topic, prefixe, run_id, tour, snapshot)
                        VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                        (*cle, json.dumps(snapshot, allow_nan=False)))
            sql.execute("""SELECT publie, snapshot->>'source_event_id' FROM yubaba_analyse_tours
                        WHERE source_topic=%s AND prefixe=%s AND run_id=%s AND tour=%s""", cle)
            publie, evenement = sql.fetchone()
            if evenement != snapshot["source_event_id"]:
                raise ValueError(f"Le tour {cle} existe avec un autre événement de clôture")
        return not publie

    def marquer_publie(self, snapshot):
        with self.connexion, self.connexion.cursor() as sql:
            sql.execute("""UPDATE yubaba_analyse_tours SET publie=TRUE
                        WHERE source_topic=%s AND prefixe=%s AND run_id=%s AND tour=%s""",
                        (self.source, self.prefixe, snapshot["run_id"], snapshot["tour"]))


def nom_topic(prefixe, categorie):
    return f"{prefixe}.{categorie}.v1"


def preparer_topics(bootstrap, source, prefixe):
    admin = AdminClient({"bootstrap.servers": bootstrap})
    presents = admin.list_topics(timeout=5).topics
    topics = {nom_topic(prefixe, c) for c in (*CATEGORIES.values(), "indicators")} | {source}
    nouveaux = [NewTopic(topic, 1, 1) for topic in sorted(topics - presents.keys())]
    if nouveaux:
        for resultat in admin.create_topics(nouveaux).values():
            try:
                resultat.result(timeout=10)
            except KafkaException as erreur:
                if erreur.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                    raise
    entree = admin.list_topics(source, timeout=5).topics[source]
    if entree.error or len(entree.partitions) != 1:
        raise ValueError("Le flux d’analyse doit avoir une seule partition")


def publier(producteur, prefixe, snapshot, messages):
    erreurs = []

    def livraison(erreur, _message):
        if erreur:
            erreurs.append(str(erreur))

    for categorie, valeur in [*messages, ("indicators", snapshot)]:
        producteur.produce(nom_topic(prefixe, categorie), key=snapshot["run_id"],
                           value=json.dumps(valeur, ensure_ascii=False, allow_nan=False).encode(),
                           callback=livraison)
        producteur.poll(0)
    if producteur.flush(12) or erreurs:
        raise RuntimeError(f"Publication des analyses incomplète : {erreurs}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"))
    parser.add_argument("--topic", default=ENTREE)
    parser.add_argument("--prefixe", default=PREFIXE)
    parser.add_argument("--run-id")
    parser.add_argument("--jusqua-fin", action="store_true")
    args = parser.parse_args()
    dsn = os.getenv("DATABASE_URL")
    if not dsn or (args.jusqua_fin and not args.run_id):
        parser.error("DATABASE_URL est requis ; --jusqua-fin requiert --run-id")
    if args.topic in {nom_topic(args.prefixe, c) for c in (*CATEGORIES.values(), "indicators")}:
        parser.error("Le topic d’entrée doit différer des topics d’analyse")
    preparer_topics(args.bootstrap, args.topic, args.prefixe)
    store = StockageAnalyse(dsn, args.topic, args.prefixe)
    consommateur = Consumer({"bootstrap.servers": args.bootstrap, "group.id": "yubaba-analyse-" + str(uuid4()),
                             "enable.auto.commit": False, "auto.offset.reset": "earliest"})
    producteur = Producer({"bootstrap.servers": args.bootstrap, "enable.idempotence": True,
                          "message.timeout.ms": 10000})
    projections = {}
    try:
        consommateur.subscribe([args.topic])
        while True:
            msg = consommateur.poll(0.5)
            if msg is None:
                continue
            if msg.error():
                raise RuntimeError(str(msg.error()))
            try:
                evenement = json.loads(msg.value())
                valider(evenement)
            except (ValueError, TypeError) as erreur:
                print(f"Événement hors contrat direct ignoré : {erreur}", file=sys.stderr)
                continue
            run = evenement["run_id"]
            if args.run_id and run != args.run_id:
                continue
            if run not in projections:
                if evenement["sequence"] != 0:
                    continue
                projections[run] = ProjectionRun()
            projection = projections[run]
            try:
                resultat = projection.recevoir(evenement)
            except (KeyError, TypeError, ValueError) as erreur:
                if args.run_id:
                    raise
                print(f"Run {run} ignoré après une erreur de projection : {erreur}", file=sys.stderr)
                del projections[run]
                continue
            if resultat:
                snapshot, messages = resultat
                snapshot["source_topic"] = args.topic
                if store.a_publier(snapshot):
                    publier(producteur, args.prefixe, snapshot, messages)
                    store.marquer_publie(snapshot)
                    print(f"{run} · tour {snapshot['tour']} enregistré et publié", flush=True)
            if evenement["event_type"] == "run_fin":
                del projections[run]
                if args.jusqua_fin:
                    return
    except KeyboardInterrupt:
        pass
    finally:
        consommateur.close()
        store.connexion.close()


if __name__ == "__main__":
    main()
