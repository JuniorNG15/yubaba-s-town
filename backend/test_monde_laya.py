import unittest
from unittest.mock import patch

from monde_laya import MondeLaya
from serveur import APIError, validate_config


SCORES = {"escalade": {"oui": .9, "non": .1}, "raison": {"enjeu": 1.0},
          "confiance_source": .7, "_source": "laya"}


class TestMondeLaya(unittest.TestCase):
    def test_niveaux_appels_et_documents_dates(self):
        with MondeLaya(rag_routage="bm25") as monde, patch.object(
                monde.routeur.laya, "evaluer", return_value=SCORES), patch(
                "monde_unifie.llm.decider", return_value={"ok": True, "choix": "Maison",
                                                         "raison": "Je reste prudente.", "ms": 4}) as appel:
            evenements = [e for _ in range(2) for e in monde.avancer()]
        routes = [e for e in evenements if e["type"] == "routage_laya"]
        self.assertEqual([e["niveau"] for e in routes], ["S2", "S1"])
        self.assertTrue(all(e["decision_llm"] and e["habitant"] == "Ilse" for e in routes))
        self.assertEqual([entree.kwargs["modele"] for entree in appel.call_args_list],
                         [routes[0]["modele"], routes[1]["modele"]])
        rag = [e for e in evenements if e["type"] == "rag"]
        self.assertTrue(rag)
        self.assertTrue(all(doc["jour"] <= e["tour"] for e in rag for doc in e["documents"]))
        self.assertTrue(all(e["moteur_rag"] == "bm25" for e in routes))

    def test_repli_vectoriel_et_ollama(self):
        with patch("rag_pgvector.CorpusVectoriel", side_effect=RuntimeError("Index indisponible")), patch(
                "monde_unifie.llm.decider", return_value={"ok": False, "erreur": "Ollama absent",
                                                         "categorie": "indisponible", "ms": 3}):
            with MondeLaya(rag_routage="vectoriel") as monde, patch.object(
                    monde.routeur.laya, "evaluer", return_value={**SCORES, "_source": "heuristique"}):
                evts = monde.avancer()
        route = next(e for e in evts if e["type"] == "routage_laya")
        self.assertEqual((route["source"], route["moteur_rag"]), ("heuristique", "bm25"))
        self.assertTrue(route["appel_effectue"])
        self.assertFalse(route["decision_llm"])
        self.assertTrue(any(e.get("composant") == "rag_vectoriel" for e in evts))

    def test_configuration_separee(self):
        validate_config({"routeur_laya": True, "rag_routage": "vectoriel"}, complete=True)
        for config in ({"rag_routage": "bm25"}, {"routeur_laya": True, "mode": "asynchrone"},
                       {"routeur_laya": True, "mode_social": "social_v2"}):
            with self.assertRaises(APIError):
                validate_config(config, complete=True)
