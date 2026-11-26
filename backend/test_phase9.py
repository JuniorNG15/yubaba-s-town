import random
import unittest
from unittest.mock import Mock

from monde import MAISON, PROFILS, Habitant, MondeAgents
from monde_info import MondeInfo
from monde_conseil import MondeConseil
from indicateurs import indicateurs
from eval_rag import metriques


def profils(n):
    return [dict(PROFILS[0], nom=f"H{i}", id=f"agent-{i}",
                 habituels=["Atelier"], role="ouvrier" if i >= 5 else "parent")
            for i in range(n)]


class Phase9Tests(unittest.TestCase):
    def test_infectes_par_noms_sans_tirage(self):
        ps = profils(7)
        ps[5]["nom"], ps[6]["nom"] = "Oren", "Silan"
        noms = ["Oren", "Silan"]
        for cls in (MondeAgents, MondeInfo, MondeConseil):
            for graine in (1, 42):
                m = cls(profils=ps, infectes_initiaux=noms, graine=graine,
                        delai_bulletin=0)
                self.assertEqual({h.nom for h in m.habitants if h.etat == "I"}, set(noms))
                self.assertEqual(m.compter(), {"S": 5, "I": 2, "R": 0})
                self.assertEqual(m.historique_infectes, [2])
                self.assertEqual(m.bulletin(), 2)
                self.assertEqual(m.rng.getstate(), random.Random(graine).getstate())
                self.assertEqual([h.id for h in m.habitants], [p["id"] for p in ps])
                m.avancer()
        self.assertEqual(noms, ["Oren", "Silan"])
        self.assertEqual(MondeAgents(infectes_initiaux=[]).compter()["I"], 0)

    def test_validation_liste_infectes(self):
        for valeur in (["Mara", "Mara"], ["Inconnu"], [1], [[]], [None],
                       "Mara", ("Mara",), None, 1.5):
            with self.subTest(valeur=valeur), self.assertRaises(ValueError):
                MondeAgents(infectes_initiaux=valeur)

    def test_ids_independants_des_noms_et_reproductibles(self):
        ps = [dict(p) for p in PROFILS]
        a = MondeAgents(profils=ps)
        for i, p in enumerate(ps):
            p["nom"] = f"Nouveau-{i}"
        b = MondeAgents(profils=ps)
        self.assertEqual([h.id for h in a.habitants], [h.id for h in b.habitants])
        self.assertTrue(all(h.id != h.nom for h in a.habitants))
        self.assertEqual(a.rng.getstate(), b.rng.getstate())
        h = Habitant(**PROFILS[0])
        autre = Habitant(**PROFILS[0])
        self.assertNotEqual(h.id, h.nom)
        self.assertNotEqual(h.id, autre.id)
        identifiant = h.id
        h.nom = "Renommé"
        self.assertEqual(h.id, identifiant)

    def test_ids_generes_evitent_ids_explicites(self):
        ps = [dict(PROFILS[0]), dict(PROFILS[1], id="habitant-1")]
        m = MondeAgents(profils=ps, infectes_initiaux=[])
        self.assertEqual(m.habitants[1].id, "habitant-1")
        self.assertNotEqual(m.habitants[0].id, m.habitants[1].id)

    def test_defaults_et_population_extensible(self):
        m = MondeAgents()
        self.assertEqual(m.compter(), {"S": 4, "I": 1, "R": 0})
        self.assertEqual(next(h.nom for h in m.habitants if h.etat == "I"),
                         random.Random(42).choice(PROFILS)["nom"])
        ps = profils(7)
        m = MondeConseil(profils=ps, infectes_initiaux=2)
        self.assertIsInstance(m, MondeInfo)
        self.assertEqual(m.compter(), {"S": 5, "I": 2, "R": 0})
        self.assertEqual(sum(h.role == "ouvrier" for h in m.habitants), 2)
        m.habitants[0].habituels.append("Puits")
        self.assertEqual(ps[0]["habituels"], ["Atelier"])
        self.assertEqual(m.historique_infectes, [2])
        self.assertEqual(MondeAgents(infectes_initiaux=0).compter()["I"], 0)

    def test_validation(self):
        for cls in (MondeAgents, MondeInfo):
            for kw in ({"beta": -0.1}, {"gamma": 1.1}, {"beta": float("nan")},
                       {"gamma": float("inf")}, {"beta": True},
                       {"delai_bulletin": -1}, {"delai_bulletin": 1.5},
                       {"infectes_initiaux": -1}, {"infectes_initiaux": 6},
                       {"infectes_initiaux": True}, {"profils": []},
                       {"profils": [PROFILS[0], PROFILS[0]]}):
                with self.subTest(cls=cls, kw=kw), self.assertRaises(ValueError):
                    cls(**kw)
        for valeur in (-1, 1.1, float("nan"), float("inf"), True):
            with self.subTest(valeur=valeur), self.assertRaises(ValueError):
                MondeInfo(params={"gain": valeur})
        for attr, valeur in (("confiance", -1), ("seuil", float("nan")),
                             ("habituels", [])):
            with self.subTest(attr=attr), self.assertRaises(ValueError):
                MondeAgents(profils=[dict(PROFILS[0], **{attr: valeur})])

    def test_petits_changements_et_bornes(self):
        m = MondeInfo(params={"hausse_confiance": 0.001})
        h = m.habitants[0]
        initial = h.croyance_puits
        evts = []
        for t in range(10):
            m._changer(evts, t, h, "puits", h.croyance_puits + 0.001)
        self.assertAlmostEqual(h.croyance_puits, initial + 0.01)
        self.assertEqual(len(evts), 10)
        self.assertEqual(evts[-1]["valeur"], h.croyance_puits)
        ancienne = h.confiance
        m._oubli_et_confiance(1, evts, 1)
        self.assertAlmostEqual(h.confiance, ancienne + 0.001)
        self.assertTrue(any(e["type"] == "confiance" and e["habitant"] == h.nom
                            and e["valeur"] == h.confiance for e in evts))
        m._changer(evts, 2, h, "puits", 2)
        self.assertEqual(h.croyance_puits, 1)
        m._changer(evts, 2, h, "puits", -1)
        self.assertEqual(h.croyance_puits, 0)

    def test_snapshot_message_et_force(self):
        m = MondeInfo(profils=profils(2), infectes_initiaux=0,
                      params={"gain": 1, "opposition": 1,
                              "confiance_meme_quartier": 1})
        a, b = m.habitants
        for h in (a, b):
            h.lieu = "Atelier"
        a.croyance_puits, a.croyance_contact = 0.8, 0.2
        b.croyance_puits, b.croyance_contact = 0.1, 0.9
        m.rng = Mock()
        m.rng.choice.side_effect = lambda xs: xs[0]
        m.rng.random.return_value = 0.75
        evts = []
        m._conversations(1, evts)
        conversations = [e for e in evts if e["type"] == "conversation"]
        self.assertEqual([e["message"] for e in conversations], ["contact", "puits"])
        self.assertTrue(all(e["accepte"] for e in conversations))
        self.assertEqual(b.croyance_puits, 1)
        self.assertEqual(b.croyance_contact, 0)

    def test_dialogue_au_marche_et_souvenir_anterieur(self):
        m = MondeInfo(profils=profils(2), infectes_initiaux=0)
        parleur, auditeur = m.habitants
        parleur.lieu = auditeur.lieu = "Marché"
        parleur.croyance_puits, parleur.croyance_contact = 0.8, 0.2
        auditeur.croyance_puits, auditeur.croyance_contact = 0.1, 0.9
        observation = "Mara semble malade (Atelier)"
        auditeur.se_souvenir(2, "vu_malade", observation, 2)
        auditeur.se_souvenir(5, "vu_malade", "Observation de ce tour", 2)
        auditeur.se_souvenir(6, "vu_malade", "Observation future", 2)
        m.rng = Mock()
        m.rng.choice.side_effect = lambda autres: autres[0]
        m.rng.random.return_value = 0.95
        evts = []
        m._conversations(5, evts)
        contacts, puits = [e for e in evts if e["type"] == "conversation"]
        self.assertIn(observation, contacts["texte"])
        self.assertEqual((puits["avec"], puits["habitant"], puits["lieu"], puits["message"]),
                         (parleur.nom, auditeur.nom, "Marché", "puits"))
        self.assertIn("l’eau du puits", puits["texte"])
        self.assertIn("Je doute", puits["reponse"])
        self.assertIn(observation, puits["reponse"])
        self.assertNotIn("Observation", contacts["texte"] + puits["reponse"])
        self.assertFalse(puits["accepte"])
        self.assertEqual(auditeur.croyance_puits, 0.1)
        self.assertIn(puits["reponse"], auditeur.archives[-1]["detail"])
        self.assertEqual(auditeur.memoire[-1], auditeur.archives[-1])

    def test_relations_individuelles_modifient_acceptation(self):
        m = MondeInfo(profils=profils(3), infectes_initiaux=0,
                      params={"gain": 0}, relations_individuelles=True)
        auditeur, premier, second = m.habitants
        for h in m.habitants:
            h.croyance_puits, h.croyance_contact = 0.8, 0.2
        second.croyance_puits, second.croyance_contact = 0.2, 0.8
        m.rng = Mock()
        m.rng.choice.side_effect = lambda autres: autres[0]
        m.rng.random.return_value = 0.56

        def echange(tour, parleur):
            for h in m.habitants:
                h.lieu = "Marché" if h in (auditeur, parleur) else MAISON
            evts = []
            m._conversations(tour, evts)
            return next(e for e in evts if e["type"] == "conversation"
                        and e["habitant"] == auditeur.nom)

        for tour, parleur, accord in ((1, premier, True), (2, second, False)):
            evt = echange(tour, parleur)
            self.assertAlmostEqual(evt["confiance_avant"], 0.70)
            self.assertEqual(evt["accord_initial"], accord)
        second.croyance_puits, second.croyance_contact = 0.8, 0.2
        accepte, refuse = echange(3, premier), echange(4, second)
        self.assertEqual([e["message"] for e in (accepte, refuse)], ["puits", "puits"])
        self.assertAlmostEqual(accepte["confiance_avant"], 0.75)
        self.assertAlmostEqual(refuse["confiance_avant"], 0.65)
        self.assertAlmostEqual(accepte["confiance_apres"], 0.80)
        self.assertAlmostEqual(refuse["confiance_apres"], 0.70)
        self.assertTrue(accepte["accepte"])
        self.assertFalse(refuse["accepte"])
        self.assertEqual(refuse["interlocuteur_id"], second.id)
        self.assertIn((second.id, auditeur.id), m.confiance_interpersonnelle)

    def test_snapshot_monde_agents(self):
        m = MondeAgents(profils=profils(2), infectes_initiaux=0, beta=0, gamma=0)
        a, b = m.habitants
        a.croyance_puits, b.croyance_puits = 0.2, 0.8
        m.avancer()
        facteur = 0.3 * (1 - 0.5 * b.confiance)
        self.assertAlmostEqual(b.croyance_puits, 0.8 + facteur * (0.2 - 0.8))

    def test_contacts_toutes_paires_et_source(self):
        for cls in (MondeAgents, MondeInfo):
            m = cls(profils=profils(4), infectes_initiaux=0, beta=1, gamma=1)
            for h in m.habitants:
                h.lieu = "Atelier"
            source = m.habitants[0]
            source.etat = "I"
            evts = []
            m._sante(1, evts)
            contacts = [e for e in evts if e["type"] == "contact"]
            self.assertEqual(len(contacts), 6)
            self.assertEqual(len({tuple(e["ids"]) for e in contacts}), 6)
            self.assertEqual(source.etat, "R")
            self.assertEqual(source.duree_infection, 1)
            contaminations = [e for e in evts if e["type"] == "contamination"]
            self.assertEqual(len(contaminations), 3)
            self.assertTrue(all(e["source_id"] == source.id for e in contaminations))
            self.assertEqual([h.duree_infection for h in m.habitants[1:]], [0, 0, 0])
            self.assertEqual(m.compter(), {"S": 0, "I": 3, "R": 1})

    def test_contacts_sains_sans_contact_maison_ni_distance(self):
        m = MondeAgents(profils=profils(5), infectes_initiaux=0, beta=1)
        for h, lieu in zip(m.habitants, ["Atelier", "Atelier", MAISON, MAISON, "Puits"]):
            h.lieu = lieu
        m.habitants[2].etat = "I"
        evts = []
        m._sante(1, evts)
        self.assertEqual(len([e for e in evts if e["type"] == "contact"]), 1)
        self.assertFalse(any(e["type"] == "contamination" for e in evts))

    def test_duree_et_guerison_geometrique(self):
        m = MondeInfo(profils=profils(1), gamma=0.2)
        h = m.habitants[0]
        m.rng = Mock()
        m.rng.random.side_effect = [0.9, 0.9, 0.1]
        for t in (1, 2):
            m._sante(t, [])
            self.assertEqual(h.etat, "I")
            self.assertEqual(h.duree_infection, t)
        evts = []
        m._sante(3, evts)
        self.assertEqual(h.etat, "R")
        self.assertEqual(h.duree_infection, 3)
        m._sante(4, [])
        self.assertEqual(h.duree_infection, 3)
        self.assertEqual(m.rng.random.call_count, 3)

    def test_probabilite_multisource(self):
        m = MondeInfo(profils=profils(3), infectes_initiaux=0, beta=0.5, gamma=0)
        for h in m.habitants:
            h.lieu = "Atelier"
        m.habitants[0].etat = m.habitants[1].etat = "I"
        m.rng = Mock()
        m.rng.random.side_effect = [0.74, 0.9, 0.9]
        evts = []
        m._sante(1, evts)
        self.assertEqual(m.habitants[2].etat, "I")
        e = next(e for e in evts if e["type"] == "contamination")
        self.assertEqual(e["source_id"], m.habitants[1].id)
        self.assertEqual(e["sources_contact"], [h.id for h in m.habitants[:2]])

    def test_sante_tirages_historiques_et_pas_cascade(self):
        for graine in range(30):
            m = MondeAgents(profils=profils(5), infectes_initiaux=0,
                            beta=0.4, gamma=0.3, graine=graine)
            for h in m.habitants:
                h.lieu = "Atelier"
            m.habitants[0].etat = m.habitants[1].etat = "I"
            reference = random.Random()
            reference.setstate(m.rng.getstate())
            infections = [i for i in range(2, 5) if reference.random() < 1 - 0.6 ** 2]
            guerisons = [i for i in range(2) if reference.random() < 0.3]
            evts = []
            m._sante(1, evts)
            self.assertEqual([i for i in range(2, 5) if m.habitants[i].etat == "I"], infections)
            self.assertEqual([i for i in range(2) if m.habitants[i].etat == "R"], guerisons)
            self.assertEqual(m.rng.getstate(), reference.getstate())
            self.assertTrue(all(e["source_id"] in {"agent-0", "agent-1"}
                                for e in evts if e["type"] == "contamination"))

    def test_beta_gamma_zero_et_seuil_exact(self):
        m = MondeInfo(profils=profils(2), beta=0, gamma=0)
        for h in m.habitants:
            h.lieu = "Atelier"
        for t in range(1, 6):
            m._sante(t, [])
        self.assertEqual(m.compter(), {"S": 1, "I": 1, "R": 0})
        self.assertEqual(next(h.duree_infection for h in m.habitants if h.etat == "I"), 5)
        m = MondeInfo(profils=profils(3), infectes_initiaux=0, beta=0.5, gamma=0)
        for h in m.habitants:
            h.lieu = "Atelier"
        m.habitants[0].etat = m.habitants[1].etat = "I"
        m.rng = Mock()
        m.rng.random.side_effect = [0.75, 0.9, 0.9]
        m._sante(1, [])
        self.assertEqual(m.habitants[2].etat, "S")

    def test_historique_risque_et_id_stable(self):
        for cls in (MondeAgents, MondeInfo, MondeConseil):
            m = cls(profils=profils(2), infectes_initiaux=0)
            h = m.habitants[0]
            identifiant = h.id
            h.se_souvenir(0, "vu_malade", "X semble malade", 2)
            m.avancer()
            self.assertAlmostEqual(h.risque_percu, 0.4)
            premiere = dict(h.decision)
            m.avancer()
            self.assertEqual(h.id, identifiant)
            self.assertEqual(len(h.historique_decisions), 2)
            self.assertEqual(h.historique_decisions[0], premiere)
            h.decision["detail"] = "modifie"
            self.assertNotEqual(h.historique_decisions[-1], h.decision)

    def test_indicateurs_consensus_faux_et_vrai(self):
        m = MondeInfo(profils=profils(3), infectes_initiaux=1)
        for h in m.habitants:
            h.croyance_puits, h.croyance_contact = 1, 0
        r = indicateurs(m)
        self.assertEqual((r["S"], r["I"], r["R"]), (2, 1, 0))
        self.assertEqual((r["accord"], r["exactitude"], r["contexte_commun"]), (1, 0, 0))
        m.habitants[0].croyance_contact = 1  # egalite : contact
        r = indicateurs(m)
        self.assertAlmostEqual(r["exactitude"], 1 / 3)
        self.assertAlmostEqual(r["contexte_commun"], 2 / 9)
        for h in m.habitants:
            h.croyance_contact = 1
        self.assertEqual(indicateurs(m)["contexte_commun"], 1)

    def test_rappel_standard_et_historique(self):
        r = metriques([1, 2, 3], set(range(10)), 3)
        self.assertEqual(r, {"precision": 1, "rappel": 0.3, "rappel_plafonne": 1})
        self.assertEqual(metriques([1, 1, 99], {1, 2}, 3)["rappel"], 0.5)
        self.assertEqual(metriques([], {1}, 3)["rappel"], 0)
        self.assertEqual(metriques([], set(), 3)["rappel"], 1)
        for k in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                metriques([], set(), k)

    def test_conseil_sans_mesure_identique_et_reproductible(self):
        for graine in range(10):
            a = MondeInfo(graine=graine)
            b = MondeConseil(graine=graine, conseil={"mesures": ()})
            for _ in range(20):
                self.assertEqual(a.avancer(), b.avancer())
                self.assertEqual(a.compter(), b.compter())
                self.assertEqual(indicateurs(a), indicateurs(b))


if __name__ == "__main__":
    unittest.main()
