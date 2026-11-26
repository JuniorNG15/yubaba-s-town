"""Pic réel d'événements et redémarrage consommateur Kafka avec doublon après crash."""
import json
from pathlib import Path
import time
from uuid import uuid4

from confluent_kafka import Consumer, Producer
from confluent_kafka.admin import AdminClient, NewTopic
from contrat import envelopper
from stockage import Store


def main():
    rid = 'charge-' + uuid4().hex
    topic = rid
    rapport = dict(success=False, run_id=rid, topic=topic, messages_uniques=1000)
    consommateur = None
    debut = time.monotonic()
    destination = Path('data/validation_robustesse.json')
    destination.parent.mkdir(exist_ok=True)
    try:
        admin = AdminClient({'bootstrap.servers': 'localhost:9092'})
        admin.create_topics([NewTopic(topic, num_partitions=1, replication_factor=1)])[topic].result(timeout=10)
        producer = Producer({'bootstrap.servers': 'localhost:9092', 'enable.idempotence': True,
                             'message.timeout.ms': 10000})
        erreurs = []
        for sequence in range(1000):
            evt = envelopper(dict(tour=sequence, habitant='Monde', type='test_charge'), rid, sequence)
            producer.produce(topic, key=rid, value=json.dumps(evt).encode(),
                             callback=lambda err, msg: erreurs.append(str(err)) if err else None)
        if producer.flush(12) or erreurs:
            raise RuntimeError(str(erreurs))
        rapport['publication_secondes'] = time.monotonic() - debut
        def consumer():
            c = Consumer({'bootstrap.servers': 'localhost:9092', 'group.id': rid,
                          'auto.offset.reset': 'earliest', 'enable.auto.commit': False})
            c.subscribe([topic])
            return c
        doublons = 0
        lectures = 0
        with Store('data/robustesse.sqlite') as store:
            store.commencer_run(rid, {'charge': 1000})
            consommateur = consumer()
            limite = time.monotonic() + 25
            while True:
                msg = consommateur.poll(.2)
                if time.monotonic() > limite:
                    raise TimeoutError('Consommation de charge incomplète')
                if msg is None or msg.error():
                    continue
                e = json.loads(msg.value())
                lectures += 1
                if not store.enregistrer(e):
                    doublons += 1
                if e['sequence'] == 19 and lectures == 20:
                    # Événement 19 durable mais offset non commité : cas crash classique.
                    consommateur.close()
                    consommateur = consumer()
                    rapport['redemarrage_effectue'] = True
                    continue
                consommateur.commit(message=msg, asynchronous=False)
                if e['sequence'] == 999:
                    break
            sequences = [e['sequence'] for e in store.evenements(rid)]
            if sequences != list(range(1000)) or doublons != 1:
                raise AssertionError(f'Perte ou doublons incorrects : {len(sequences)}, {doublons}')
        rapport.update(success=True, lectures=lectures, doublons_ignores=doublons,
                       duree_secondes=time.monotonic()-debut)
    except Exception as exc:
        rapport['error'] = str(exc)
    finally:
        if consommateur:
            consommateur.close()
        destination.write_text(json.dumps(rapport, indent=2), encoding='utf-8')
    print(json.dumps(rapport))
    return 0 if rapport['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
