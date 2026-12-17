"""Pont JSON-lines Kafka vers Godot.

Commande reproductible : toujours préciser le même run-id que le producteur :
python backend/pont.py --topic evenements-monde-v1 --run-id demo-001
Sans --run-id, le premier run v1 valide est sélectionné pour la connexion.

Avec un run-id, le pont démarre en fin de topic (``latest``) et tamponne en
continu les événements adaptés de ce run : un client Godot qui se connecte plus
tard reçoit immédiatement tout l'historique du run sans balayer les runs
précédents accumulés dans le topic. Sans run-id, l'historique complet est relu
depuis le début (``earliest``) comme auparavant.
"""
import argparse
import json
import os
import select
import socket
import sys
import threading
from uuid import uuid4
from confluent_kafka import Consumer, KafkaException, TopicPartition

if __package__:
    from .contrat import valider
    from .adaptateur_evenements import adapter
else:
    from contrat import valider
    from adaptateur_evenements import adapter

TOPIC = 'evenements-monde-v1'
SERVEUR_KAFKA = os.environ.get('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
HOTE, PORT = '0.0.0.0', 8765


def _constante_invalide(valeur):
    raise ValueError(f'Constante JSON interdite : {valeur}')


def _objet_unique(paires):
    objet = {}
    for cle, valeur in paires:
        if cle in objet:
            raise ValueError(f'Clé JSON dupliquée : {cle}')
        objet[cle] = valeur
    return objet


class Pompe:
    """Consomme Kafka en continu et tamponne les événements adaptés du run."""

    def __init__(self, topic=TOPIC, run_id=None, bootstrap=SERVEUR_KAFKA):
        self.run_id = run_id
        self.vus = set()
        self.tampon = []
        self.verrou = threading.Lock()
        self.arrete = threading.Event()
        self.pret = threading.Event()
        # Sans run-id, on relit tout l'historique ; avec un run-id, on se cale
        # en fin de topic pour ne pas rejouer les runs antérieurs.
        self.consommateur = Consumer({
            'bootstrap.servers': bootstrap,
            'group.id': 'pont-' + str(uuid4()),
            'auto.offset.reset': 'earliest' if run_id is None else 'latest',
            'enable.auto.commit': False,
        })
        self.consommateur.subscribe([topic])
        self.fil = threading.Thread(target=self._boucle, daemon=True)

    def demarrer(self):
        self.fil.start()

    def _se_caler_en_fin(self):
        for tp in self.consommateur.assignment():
            try:
                _, haut = self.consommateur.get_watermark_offsets(tp, timeout=2.0)
                self.consommateur.seek(TopicPartition(tp.topic, tp.partition, haut))
            except (KafkaException, RuntimeError):
                pass

    def _boucle(self):
        # Attendre l'assignation des partitions avant d'annoncer la disponibilité.
        while not self.arrete.is_set():
            self.consommateur.poll(0.2)
            if self.consommateur.assignment():
                break
        if self.run_id is not None:
            self._se_caler_en_fin()
        self.pret.set()
        while not self.arrete.is_set():
            msg = self.consommateur.poll(0.5)
            if msg is None:
                continue
            if msg.error():
                print(f'Erreur Kafka : {msg.error()}', file=sys.stderr, flush=True)
                continue
            try:
                e = json.loads(msg.value(), parse_constant=_constante_invalide,
                               object_pairs_hook=_objet_unique)
                valider(e)
            except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError) as exc:
                print(f'Événement ignoré : {exc}', file=sys.stderr, flush=True)
                continue
            if self.run_id is None:
                self.run_id = e['run_id']
                print(f'Run sélectionné : {self.run_id}', flush=True)
            if e['run_id'] != self.run_id or e['event_id'] in self.vus:
                continue
            self.vus.add(e['event_id'])
            for evt in adapter(e):
                # Godot attend des événements plats (type, tour, habitant...).
                # On retire l'enveloppe v1 et on ajoute run_id/event_id pour que
                # le filtre de run et la déduplication fonctionnent côté front.
                evt = dict(evt)
                for cle in ('schema_version', 'payload', 'event_type', 'sequence'):
                    evt.pop(cle, None)
                evt['run_id'] = str(e.get('run_id', self.run_id or ''))
                if not evt.get('event_id'):
                    evt['event_id'] = str(uuid4())
                try:
                    valeur = json.dumps(evt, ensure_ascii=False,
                                        allow_nan=False).encode('utf-8') + b'\n'
                except (TypeError, ValueError, OverflowError, RecursionError) as exc:
                    print(f'Événement adapté ignoré : {exc}', file=sys.stderr, flush=True)
                    continue
                with self.verrou:
                    self.tampon.append(valeur)

    def instantane(self):
        with self.verrou:
            return list(self.tampon), len(self.tampon)


def servir_client(client, pompe):
    """Envoie le tampon du run puis suit les nouveaux événements."""
    envoyes = 0
    try:
        instantane, total = pompe.instantane()
        for valeur in instantane:
            client.sendall(valeur)
            envoyes += 1
        index = total
        while True:
            instantane, total = pompe.instantane()
            while index < total:
                client.sendall(instantane[index])
                index += 1
                envoyes += 1
            # Détecte une fermeture côté Godot sans bloquer l'envoi.
            lisibles, _, _ = select.select([client], [], [], 0.2)
            if lisibles:
                try:
                    if not client.recv(1, socket.MSG_PEEK):
                        break
                except OSError:
                    break
    except OSError as exc:
        print(f'Connexion Godot terminée ({envoyes} événements) : {exc}', flush=True)
    finally:
        client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', default=TOPIC)
    parser.add_argument('--run-id')
    parser.add_argument('--port', type=int, default=PORT)
    parser.add_argument('--bootstrap', default=SERVEUR_KAFKA)
    args = parser.parse_args()
    pompe = None
    try:
        pompe = Pompe(args.topic, args.run_id, args.bootstrap)
        pompe.demarrer()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as serveur:
            serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            serveur.bind((HOTE, args.port))
            serveur.listen(8)
            serveur.settimeout(1.0)
            # PONT_PRET n'est émis qu'une fois le consommateur calé en fin de
            # topic : le moteur peut alors publier sans être manqué.
            if not pompe.pret.wait(timeout=8.0):
                print('Avertissement : consommateur non assigné', file=sys.stderr, flush=True)
            print(f'PONT_PRET {HOTE}:{args.port}', flush=True)
            while True:
                try:
                    client, _ = serveur.accept()
                except socket.timeout:
                    continue
                # Chaque client (Godot, validation) reçoit le tampon puis le direct.
                threading.Thread(target=servir_client, args=(client, pompe),
                                 daemon=True).start()
    except KeyboardInterrupt:
        return 0
    except (OSError, KafkaException, ValueError) as exc:
        print(f'Échec du pont : {exc}', file=sys.stderr, flush=True)
        return 1
    finally:
        if pompe is not None:
            pompe.arrete.set()
            try:
                pompe.consommateur.close()
            except Exception:
                pass


if __name__ == '__main__':
    sys.exit(main())
