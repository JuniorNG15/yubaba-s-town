"""Pont JSON-lines Kafka vers Godot.

Commande reproductible : toujours préciser le même run-id que le producteur :
python backend/pont.py --topic evenements-monde-v1 --run-id demo-001
Sans --run-id, le premier run v1 valide est sélectionné pour la connexion.
"""
import argparse
import json
import socket
import sys
from uuid import uuid4
from confluent_kafka import Consumer, KafkaException

if __package__:
    from .contrat import valider
else:
    from contrat import valider

TOPIC = 'evenements-monde-v1'
SERVEUR_KAFKA = 'localhost:9092'
HOTE, PORT = '127.0.0.1', 8765


def _constante_invalide(valeur):
    raise ValueError(f'Constante JSON interdite : {valeur}')


def _objet_unique(paires):
    objet = {}
    for cle, valeur in paires:
        if cle in objet:
            raise ValueError(f'Clé JSON dupliquée : {cle}')
        objet[cle] = valeur
    return objet


def servir(client, topic=TOPIC, run_id=None, bootstrap=SERVEUR_KAFKA):
    """Transmet un run v1 ; déduplique par event_id pour cette connexion."""
    consommateur = None
    vus = set()
    envoyes = 0
    try:
        consommateur = Consumer({
            'bootstrap.servers': bootstrap,
            'group.id': 'pont-' + str(uuid4()),
            'auto.offset.reset': 'earliest',
            'enable.auto.commit': False,
        })
        consommateur.subscribe([topic])
        while True:
            msg = consommateur.poll(0.5)
            if msg is None:
                continue
            if msg.error():
                print(f'Erreur Kafka : {msg.error()}', file=sys.stderr, flush=True)
                continue
            try:
                e = json.loads(msg.value(), parse_constant=_constante_invalide,
                               object_pairs_hook=_objet_unique)
                valider(e)
                valeur = json.dumps(e, ensure_ascii=False, allow_nan=False).encode('utf-8')
            except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError) as exc:
                print(f'Événement ignoré : {exc}', file=sys.stderr, flush=True)
                continue
            if run_id is None:
                run_id = e['run_id']
                print(f'Run sélectionné : {run_id}', flush=True)
            if e['run_id'] != run_id or e['event_id'] in vus:
                continue
            client.sendall(valeur + b'\n')
            vus.add(e['event_id'])
            envoyes += 1
    except OSError as exc:
        print(f'Connexion Godot terminée ({envoyes} événements) : {exc}', flush=True)
    finally:
        try:
            if consommateur is not None:
                consommateur.close()
        finally:
            client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--topic', default=TOPIC)
    parser.add_argument('--run-id')
    parser.add_argument('--port', type=int, default=PORT)
    parser.add_argument('--bootstrap', default=SERVEUR_KAFKA)
    args = parser.parse_args()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as serveur:
            serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            serveur.bind((HOTE, args.port))
            serveur.listen(1)
            serveur.settimeout(1.0)
            print(f'PONT_PRET {HOTE}:{args.port}', flush=True)
            while True:
                try:
                    client, _ = serveur.accept()
                except socket.timeout:
                    continue
                client.settimeout(5.0)
                servir(client, args.topic, args.run_id, args.bootstrap)
    except KeyboardInterrupt:
        return 0
    except (OSError, KafkaException, ValueError) as exc:
        print(f'Échec du pont : {exc}', file=sys.stderr, flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
