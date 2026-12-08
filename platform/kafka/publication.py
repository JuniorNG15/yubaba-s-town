"""Publication des enveloppes d'événements de simulation sur Kafka.

Toutes les enveloppes v1 sont publiées sur le sujet générique
``evenements-monde-v1``, consommé par ``platform.indicators.consumer``.
La clé du message est le ``run_id`` : un consommateur peut filtrer un run.
"""

from __future__ import annotations

import json

from backend.contrat import valider

TOPIC_DEFAUT = "evenements-monde-v1"


class PublicationKafka:
    """Encapsule un producteur Kafka et publie des enveloppes contractuelles v1."""

    def __init__(self, bootstrap: str, topic: str = TOPIC_DEFAUT, producer=None):
        if producer is None:
            from confluent_kafka import Producer

            producer = Producer({
                "bootstrap.servers": bootstrap,
                "enable.idempotence": True,
                "message.timeout.ms": 10000,
            })
        self._producer = producer
        self.topic = topic

    def publier(self, enveloppe: dict) -> None:
        """Valide puis publie une enveloppe déjà construite par ``contrat.envelopper``."""
        valider(enveloppe)
        self._producer.produce(
            self.topic,
            key=enveloppe["run_id"].encode("utf-8"),
            value=json.dumps(enveloppe, ensure_ascii=False).encode("utf-8"),
        )

    def flush(self, timeout: float = 10.0) -> int:
        return self._producer.flush(timeout)

    def close(self) -> None:
        self.flush()
