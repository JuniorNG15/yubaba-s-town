import copy
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import llm
from monde_unifie import MondeUnifie


class UnifieTests(unittest.TestCase):
    def test_scenario_et_reproductibilite(self):
        a, b = MondeUnifie(graine=8), MondeUnifie(graine=8)
        self.assertEqual([h.nom for h in a.habitants if h.etat == "I"], ["Oren", "Silan"])
        self.assertEqual(len({h.id for h in a.habitants}), 7)
        for _ in range(40):
            self.assertEqual(a.avancer(), b.avancer())
            self.assertEqual(sum(a.compter().values()), 7)

    def test_regles_ne_contacte_pas_llm(self):
        with patch("llm.decider", side_effect=AssertionError("Appel LLM interdit")):
            m = MondeUnifie(rag=True)
            for _ in range(10):
                m.avancer()

    def test_hybride_sortie_et_fermetures(self):
        with patch("llm.decider", return_value=dict(ok=True, choix="Maison", raison="Prudence", ms=1)) as appel:
            m = MondeUnifie(strategie="hybride", rag=True)
            evts = m.avancer()
            self.assertTrue(any(e["type"] == "appel_llm" for e in evts))
            self.assertEqual(next(h for h in m.habitants if h.nom == "Ilse").decision["regle"], "LLM")
            m.lieux_fermes = {"Marché": 0, "École": 0, "Puits": 0}
            m._decider(next(h for h in m.habitants if h.nom == "Ilse"), 0, False)
            self.assertEqual(appel.call_count, 1)

    def test_indisponible_circuit_et_repli_trace(self):
        with patch("llm.decider", return_value=dict(ok=False, erreur="arrêt", categorie="indisponible", ms=2)) as appel:
            m = MondeUnifie(strategie="hybride", llm_reessai_tours=5)
            evts = []
            for _ in range(5):
                evts += m.avancer()
            self.assertEqual(appel.call_count, 1)
            self.assertEqual(m.stats["replis"], 5)
            self.assertEqual(sum(e["type"] == "erreur_technique" for e in evts), 1)
            self.assertEqual(sum(e["type"] == "decision" and e["regle"].startswith("REPLI_") for e in evts), 5)

    def test_rag_pas_futur_ni_etiquettes_et_lecture_unique(self):
        m = MondeUnifie(rag=True)
        documents = []
        for _ in range(16):
            evts = m.avancer()
            for e in evts:
                if e["type"] == "rag":
                    for d in e["documents"]:
                        self.assertLessEqual(d["jour"], e["tour"])
                        self.assertNotIn("verite", d)
                        self.assertNotIn("tags", d)
                        documents.append(d["id"])
        self.assertIn("D20", documents)
        ilse = next(h for h in m.habitants if h.nom == "Ilse")
        ids = [s["detail"].split()[0] for s in ilse.memoire if s["genre"] == "document"]
        self.assertEqual(len(ids), len(set(ids)))

    def test_changer_verite_ne_change_pas_decisions(self):
        a, b = MondeUnifie(rag=True), MondeUnifie(rag=True)
        b.base.docs = copy.deepcopy(b.base.docs)
        for d in b.base.docs:
            d["verite"] = "faux" if d["verite"] == "vrai" else "vrai"
        for _ in range(20):
            self.assertEqual(a.avancer(), b.avancer())

    def test_llm_reponses_invalides(self):
        for contenu in ('[]', '{}', '{"choix":"Maison","raison":null}',
                        '{"choix":"Maison","raison":""}', 'pas du json'):
            rep = io.BytesIO(json.dumps({"message": {"content": contenu}}).encode())
            with patch("urllib.request.urlopen", return_value=rep):
                r = llm.decider("profil", "question", ["Maison"])
                self.assertFalse(r["ok"])
                self.assertEqual(r["categorie"], "reponse_invalide")

    def test_quota_et_timeout(self):
        for erreur, attendu in ((HTTPError("local", 429, "quota", {}, None), "quota"),
                                (TimeoutError("lent"), "delai_depasse")):
            with patch("urllib.request.urlopen", side_effect=erreur):
                self.assertEqual(llm.decider("p", "q", ["Maison"])["categorie"], attendu)

    def test_memoire_ancienne_et_filtre_temporel(self):
        h = MondeUnifie().habitants[0]
        h.se_souvenir(1, "observation", "Rencontre singulière au puits", 1)
        for tour in range(2, 50):
            h.se_souvenir(tour, "bulletin", "Cas de fièvre", 3)
        self.assertFalse(any(m["tour"] == 1 for m in h.memoire))
        res = h.retrouver_souvenirs("singulière puits", 20, 2)
        self.assertTrue(any(m["tour"] == 1 for m in res))
        self.assertTrue(all(m["tour"] <= 20 for m in res))

    def test_sortie_role_explicitement_detectee(self):
        contenu = json.dumps(dict(choix="Maison", raison="Je suis une IA et je refuse ce rôle."))
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps({"message": {"content": contenu}}).encode())):
            self.assertEqual(llm.decider("p", "q", ["Maison"])["categorie"], "hors_role_heuristique")

    def test_injection_accessible_au_prochain_tour(self):
        m = MondeUnifie()
        avant = m.habitants[0].croyance_puits
        m.injecter("Le puits est sain", valeur=0, source="Dispensaire")
        self.assertEqual(m.habitants[0].croyance_puits, avant)
        evts = m.avancer()
        self.assertTrue(any(e["type"] == "injection" and e["tour"] == 1 for e in evts))
        self.assertLess(m.habitants[0].croyance_puits, avant)


if __name__ == "__main__":
    unittest.main()
