import json
import unittest
from pathlib import Path
from unittest.mock import patch

from contrat import envelopper, valider
from producteur_monde import POLITIQUES
from serveur import APIError, validate_config
from social_v2 import poids, reviser
from temps import MondeTemporel


def jouer(variante):
    config = json.loads((Path(__file__).resolve().parents[1] / "config/social_v2.json").read_text())
    tours = config.pop("tours")
    config.pop("pause")
    config["conseil"] = POLITIQUES[config.pop("politique")]
    config["demonstration_sociale"] = variante
    with MondeTemporel(**config) as monde:
        return [e for _ in range(tours) for e in monde.avancer()]


class TestSocialV2(unittest.TestCase):
    def test_formulations_limitees_sans_effet_metier(self):
        def plusieurs_rumeurs(active):
            with MondeTemporel(mode_social="social_v2", dialogues_ollama=active) as monde:
                for i in range(3):
                    monde.injecter(f"Texte personnel {i}", identifiant=f"origine-{i}")
                return [e for _ in range(40) for e in monde.avancer()]

        with patch("social_v2.llm.decider", return_value={"ok": True, "choix": "relais", "ms": 3}) as llm:
            reference = plusieurs_rumeurs(False)
            llm.assert_not_called()
            resultat = plusieurs_rumeurs(True)
        self.assertEqual(llm.call_count, 2)
        self.assertTrue(all("Texte personnel" not in appel.args[1] for appel in llm.call_args_list))
        for avant, apres in zip(reference, resultat):
            formulation = apres.pop("formulation", None)
            if formulation:
                self.assertEqual(formulation["statut"], "ollama")
                index = formulation["acte_id"] - 1
                self.assertIn("en premier", apres["actes"][index]["texte"])
                apres["actes"][index]["texte"] = avant["actes"][index]["texte"]
        self.assertEqual(resultat, reference)

    def test_echec_ollama_garde_la_question(self):
        with patch("social_v2.llm.decider", return_value={
                "ok": False, "categorie": "delai_depasse", "ms": 12}) as llm:
            with MondeTemporel(mode_social="social_v2", dialogues_ollama=True) as monde:
                monde.injecter("Rumeur", identifiant="r1")
                monde.injecter("Une autre rumeur", identifiant="r2")
                evenements = [e for _ in range(40) for e in monde.avancer()]
        llm.assert_called_once()
        discussion = next(e for e in evenements if "formulation" in e)
        self.assertEqual(discussion["formulation"]["statut"], "repli")
        self.assertTrue(any(acte["texte"] == "Sur quoi te fondes-tu ?" for acte in discussion["actes"]))
    def test_variantes_sur_le_chemin_reel(self):
        with patch("monde_unifie.llm.decider", side_effect=AssertionError("appel inattendu")):
            objection = jouer("objection")
            sans = jouer("sans_objection")
            self.assertEqual(objection, jouer("objection"))
        discussion = next(e for e in objection if len(e.get("participants", [])) == 3)
        autre = next(e for e in sans if len(e.get("participants", [])) == 3)
        self.assertEqual(discussion["tour"], autre["tour"])
        self.assertEqual(discussion["avant"], autre["avant"])
        self.assertNotEqual(discussion["apres"], autre["apres"])
        self.assertEqual({p["nom"] for p in discussion["participants"]}, {"Tomas", "Mara", "Ilse"})
        observation = discussion["preuves"][1]
        self.assertTrue(any(e["tour"] == observation["tour"] and e["habitant"] == "Mara"
                            and e["type"] == "souvenir" and e["detail"] == observation["texte"]
                            for e in objection))
        lien = next(e["suite_sociale"] for e in objection
                    if e.get("suite_sociale", {}).get("discussion_id") == discussion["discussion_id"])
        lien_sans = next(e["suite_sociale"] for e in sans
                         if e.get("suite_sociale", {}).get("discussion_id") == autre["discussion_id"])
        self.assertTrue(lien["causal"])
        self.assertFalse(lien_sans["causal"])
        self.assertNotIn("Puits", lien["destinations"])
        self.assertIn("Puits", lien["destinations_sans"])
        self.assertEqual(lien["discussion_id"], discussion["discussion_id"])
        valider(envelopper(discussion, "social-test", 0))

    def test_qualite_confiance_credibilite_et_objection(self):
        preuve = dict(fiabilite=0.9, pertinence=0.9, incertitude=0.1)
        rumeur = dict(fiabilite=0.3, pertinence=0.9, incertitude=0.5)
        self.assertGreater(poids(preuve, 0.7), poids(rumeur, 0.7))
        self.assertGreater(poids(preuve, 0.7), poids(preuve, 0.3))
        self.assertGreater(poids(preuve, 0.7, 0.9), poids(preuve, 0.7, 0.2))
        self.assertEqual(poids(preuve, 0.7, objection=1), 0)

    def test_provenance_et_bornes(self):
        evaluees = set()
        apres, retenues, _ = reviser(0.99, [("origine", 0.8), ("origine", 0.8)], evaluees)
        self.assertEqual(retenues, {"origine": 0.8})
        self.assertEqual(apres, 1)
        self.assertEqual(reviser(0.5, [("origine", 0.8)], evaluees)[0], 0.5)
        self.assertEqual(reviser(0.01, [("autre", -1)], evaluees)[0], 0)

    def test_configuration_restreinte(self):
        validate_config({"mode_social": "social_v2"}, complete=True)
        with self.assertRaises(APIError):
            validate_config({"mode_social": "social_v2", "mode": "asynchrone"}, complete=True)
        with self.assertRaises(ValueError):
            MondeTemporel(mode_social="social_v2", strategie="hybride")

    def test_absence_de_preuve_et_legacy_compatible(self):
        with MondeTemporel(mode_social="social_v2") as monde:
            monde.injecter("Rumeur", identifiant="test")
            discussions = [e for e in monde.avancer() if e["type"] == "discussion_sociale"]
            self.assertTrue(discussions)
            self.assertTrue(all(not e["preuves"] and e["avant"] == e["apres"] for e in discussions))
        with MondeTemporel() as implicite, MondeTemporel(mode_social="legacy") as explicite:
            for _ in range(40):
                self.assertEqual(implicite.avancer(), explicite.avancer())

    def test_toutes_les_rencontres_et_relais_en_population_etendue(self):
        with MondeTemporel(mode_social="social_v2", nombre_agents=12) as monde:
            monde.injecter("Le puits est en cause", identifiant="rumeur-test")
            participants = set()
            destinataires = set()
            positions = set()
            echanges_multiples = False
            historique = {}
            reprises = 0
            for tour in range(1, 41):
                evenements = monde.avancer()
                discussions = [e for e in evenements if e["type"] == "discussion_sociale"]
                self.assertFalse(any(e["type"] == "conversation" for e in evenements))
                attendus = {h.nom for h in monde.habitants if h.lieu != "Maison" and
                            any(a is not h and a.lieu == h.lieu for a in monde.habitants)}
                self.assertEqual({e["habitant"] for e in discussions}, attendus)
                echanges_multiples |= len(discussions) > len(attendus)
                self.assertLessEqual(len(discussions), 2 * len(attendus))
                self.assertEqual(len({e["discussion_id"] for e in discussions}), len(discussions))
                for e in discussions:
                    reprise = e.get("reprise")
                    self.assertEqual(len(e["actes"]), 6 if reprise else 5)
                    if reprise:
                        precedent = historique[reprise["discussion_id"]]
                        self.assertLess(precedent["tour"], e["tour"])
                        self.assertEqual(precedent["habitant"], e["habitant"])
                        self.assertEqual(precedent["sujet"], e["sujet"])
                        self.assertEqual(e["actes"][0]["type"], "rappel")
                        reprises += 1
                    historique[e["discussion_id"]] = e
                    positions.add(e["actes"][-2]["type"])
                    participants.update(p["nom"] for p in e["participants"])
                    if any(p["type"] == "rumeur" for p in e["preuves"]):
                        self.assertNotIn(e["habitant"], destinataires)
                        destinataires.add(e["habitant"])
                        self.assertEqual(e["preuves"][0]["provenance"], "rumeur-test")
            self.assertIn("Habitant 8", participants)
            self.assertGreater(len(destinataires), 1)
            self.assertTrue(echanges_multiples)
            self.assertGreater(reprises, 0)
            self.assertEqual(positions, {"accord", "objection"})

    def test_decision_contrefactuelle_sans_consommation_aleatoire_excedentaire(self):
        from random import Random

        with MondeTemporel(graine=3698, beta=0.25, mode_social="social_v2",
                           demonstration_sociale="objection") as monde:
            for _ in range(24):
                monde.avancer()
            tomas = next(h for h in monde.habitants if h.nom == "Tomas")
            monde.rng.seed(0)
            tirage_reel = Random(0)
            tirage_reel.choice(["Marché"])
            monde._liens_sociaux = {}
            choix = monde._decider(tomas, risque=0.0, a_vu_malade=False)
            lien = monde._liens_sociaux[tomas.id]
            self.assertEqual(choix[0], "Marché")
            self.assertEqual(lien["choix_sans"], "Puits")
            self.assertTrue(lien["destination_modifiee"])
            self.assertEqual(monde.rng.getstate(), tirage_reel.getstate())
