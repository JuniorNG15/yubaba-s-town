import unittest

from backend.analyse_kafka import ProjectionRun, publier
from backend.contrat import envelopper


class ProducteurTest:
    def __init__(self):
        self.messages = []

    def produce(self, topic, key, value, callback):
        self.messages.append((topic, key, value))
        callback(None, None)

    def poll(self, _):
        pass

    def flush(self, _):
        return 0


def evenement(typ, sequence, tour=0, run="a", agent="agent", **payload):
    return envelopper(dict(type=typ, tour=tour, agent_id=agent, **payload), run, sequence)


class TestAnalyseKafka(unittest.TestCase):
    def test_projetter_un_tour_complet_et_reporter_les_croyances(self):
        a, b = ProjectionRun(), ProjectionRun()
        init = dict(croyance_contact=.7, croyance_puits=.2, confiance=.8)
        self.assertIsNone(a.recevoir(evenement("init", 0, **init)))
        self.assertIsNone(b.recevoir(evenement("init", 0, run="b", **{**init, "confiance": .3})))
        self.assertIsNone(a.recevoir(evenement("croyance", 1, cible="puits", valeur=.9)))
        snapshot, messages = a.recevoir(evenement("tour_fin", 2))
        self.assertEqual(snapshot["croyances_dominantes"], {"contact": 0., "puits": 1.})
        self.assertEqual(snapshot["confiance_dispensaire"], .8)
        self.assertEqual([cat for cat, _ in messages], ["beliefs"])
        suivant, messages = a.recevoir(evenement("tour_fin", 3, tour=1))
        self.assertEqual(suivant["croyances_dominantes"], snapshot["croyances_dominantes"])
        self.assertFalse(messages)
        self.assertEqual(b.recevoir(evenement("tour_fin", 1, run="b"))[0]["confiance_dispensaire"], .3)

    def test_ordonnancement_et_fanout(self):
        projection = ProjectionRun()
        init = evenement("init", 0, croyance_contact=.7, croyance_puits=.2, confiance=.8)
        projection.recevoir(init)
        self.assertIsNone(projection.recevoir(init))
        with self.assertRaisesRegex(ValueError, "attendue 1"):
            projection.recevoir(evenement("tour_fin", 2))
        projection.recevoir(evenement("discussion_sociale", 1))
        projection.recevoir(evenement("etat_sanitaire", 2))
        snapshot, messages = projection.recevoir(evenement("tour_fin", 3))
        kafka = ProducteurTest()
        publier(kafka, "test", snapshot, messages)
        self.assertEqual([(topic, key) for topic, key, _ in kafka.messages],
                         [("test.discussions.v1", "a"), ("test.health.v1", "a"),
                          ("test.indicators.v1", "a")])
