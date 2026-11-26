import json
import time
from uuid import uuid4
from confluent_kafka import Consumer, Producer

TOPIC = "evenements-monde"
SERVEUR = "localhost:9092"

def main():
    """Test manuel réel ; aucun accès réseau lors de l'import par unittest."""
    identifiant = str(uuid4())
    producteur = Producer({"bootstrap.servers": SERVEUR, "message.timeout.ms": 10000})
    erreurs = []
    evt = {"tour": 0, "habitant": "Mara", "type": "test", "test_id": identifiant}
    producteur.produce(TOPIC, key="Mara", value=json.dumps(evt).encode(),
                       callback=lambda err, msg: erreurs.append(str(err)) if err else None)
    if producteur.flush(12) or erreurs:
        raise RuntimeError(f"Échec publication : {erreurs}")
    consommateur = Consumer({"bootstrap.servers": SERVEUR, "group.id": "test-" + identifiant,
                            "auto.offset.reset": "earliest", "enable.auto.commit": False})
    try:
        consommateur.subscribe([TOPIC])
        fin = time.monotonic() + 15
        while time.monotonic() < fin:
            msg = consommateur.poll(0.5)
            if msg is None or msg.error():
                continue
            e = json.loads(msg.value())
            if e.get("test_id") == identifiant:
                print("KAFKA_TEST_OK", identifiant)
                return
        raise TimeoutError("Le message de cet essai n'a pas été reçu")
    finally:
        consommateur.close()


if __name__ == "__main__":
    main()
