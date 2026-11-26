"""Crée le topic v1 à une partition, sans supprimer de données existantes."""
import argparse
from confluent_kafka.admin import AdminClient, NewTopic


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bootstrap", default="localhost:9092")
    p.add_argument("--topic", default="evenements-monde-v1")
    a = p.parse_args()
    admin = AdminClient({"bootstrap.servers": a.bootstrap})
    meta = admin.list_topics(timeout=10)
    if a.topic not in meta.topics:
        admin.create_topics([NewTopic(a.topic, num_partitions=1, replication_factor=1)])[a.topic].result(timeout=15)
    topic = admin.list_topics(a.topic, timeout=10).topics[a.topic]
    if topic.error or len(topic.partitions) != 1:
        raise RuntimeError("Une partition unique est requise pour l'ordre global du run")
    print(f"KAFKA_PRET {a.topic} (1 partition)")


if __name__ == "__main__":
    main()
