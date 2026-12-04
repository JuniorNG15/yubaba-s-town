import unittest
from unittest.mock import patch

from contrat import envelopper
from indicateurs import indicateurs
from monde_sanitaire import MondeSanitaire
from rejeu import verifier
from serveur import APIError, validate_config


def journal(social=False):
    with MondeSanitaire(graine=0, beta=.65, gamma=.15, nombre_agents=12,
                       mode_social="social_v2" if social else "legacy", conseil={"mesures": ()}) as monde:
        if social:
            monde.injecter("Le puits est en cause", identifiant="essai")
        habitants = {h.id: h for h in monde.habitants}
        evenements = [dict(evt, agent_id=evt["id"], **monde.etat_detaille(habitants[evt["id"]]))
                      for evt in monde.evenements_init()]
        for t in range(36):
            if t:
                evenements.extend(monde.avancer())
            evenements.append(dict(tour=t, habitant="Monde", type="indicateurs",
                                   sante_detaillee=monde.compte_sanitaire(), **indicateurs(monde)))
            evenements.append(dict(tour=t, habitant="Monde", type="tour_fin"))
        evenements.append(dict(tour=35, habitant="Monde", type="run_fin", sir=monde.compter(),
                               sante_detaillee=monde.compte_sanitaire()))
    return evenements


class TestMondeSanitaire(unittest.TestCase):
    def test_affecter_ollama_a_un_habitant_en_sante_sociale(self):
        affectations = {"corvale-003": "qwen2.5:1.5b-instruct"}
        validate_config({"mode_sanitaire": "etendu", "mode_social": "social_v2",
                         "affectations": affectations}, complete=True)
        with patch("monde_unifie.llm.decider", return_value={
                "ok": True, "choix": "Maison", "raison": "Je reste prudente.", "ms": 4}) as appel:
            with MondeSanitaire(mode_social="social_v2", affectations=affectations) as monde:
                evenements = monde.avancer()
                decision = next(e for e in evenements if e["type"] == "decision" and e["habitant"] == "Ilse")
                self.assertEqual((decision["regle"], decision["modele_prevu"]),
                                 ("LLM", affectations["corvale-003"]))
                self.assertTrue(any(e["type"] == "discussion_sociale" for e in evenements))
                monde.sante["corvale-003"].isole = True
                decision = next(e for e in monde.avancer() if e["type"] == "decision" and e["habitant"] == "Ilse")
                self.assertEqual((decision["regle"], decision["choix"]), ("R5_isolement", "Maison"))
        appel.assert_called_once()

    def test_transitions_reproductibles_et_rejeu(self):
        evenements = journal()
        self.assertEqual(evenements, journal())
        transitions = {e["etat_sanitaire"] for e in evenements if e["type"] == "etat_sanitaire"}
        self.assertEqual(transitions, {"E", "Ia", "Is", "D", "R"})
        self.assertTrue(any(e.get("regle") == "R5_isolement" and e["choix"] == "Maison"
                            for e in evenements))
        aux_ids = {e["habitant"]: e["id"] for e in evenements if e["type"] == "init"}
        for e in evenements:
            e["agent_id"] = aux_ids.get(e["habitant"], e["habitant"])
        resultat = verifier([envelopper(e, "sanitaire", i) for i, e in enumerate(evenements)], "sanitaire")
        self.assertEqual(resultat["sir"], evenements[-1]["sir"])
        transition = next(e for e in evenements if e["type"] == "etat_sanitaire")
        transition["etat_avant"] = "R"
        with self.assertRaisesRegex(ValueError, "Transition sanitaire"):
            verifier([envelopper(e, "sanitaire", i) for i, e in enumerate(evenements)], "sanitaire")

    def test_beta_et_gamma_nuls(self):
        with MondeSanitaire(graine=0, beta=0, gamma=0) as monde:
            for _ in range(20):
                self.assertFalse(any(e["type"] in ("guerison", "contamination") for e in monde.avancer()))
            self.assertEqual(monde.compter(), {"S": 5, "I": 2, "R": 0})

    def test_options_api(self):
        validate_config({"mode_sanitaire": "etendu", "nombre_agents": 12}, complete=True)
        validate_config({"mode_sanitaire": "etendu", "mode_social": "social_v2"}, complete=True)
        for choix in ({"mode_social": "social_v2", "demonstration_sociale": "objection"},
                      {"strategie": "hybride"}, {"rag": True},
                      {"mode": "asynchrone"}, {"affectations": {"corvale-001": "qwen2.5:1.5b-instruct"}}):
            with self.assertRaises(APIError):
                validate_config({"mode_sanitaire": "etendu", **choix}, complete=True)

    def test_objectif_tomas_et_priorites(self):
        validate_config({"mode_sanitaire": "etendu", "objectif_tomas": True}, complete=True)
        with self.assertRaises(APIError):
            validate_config({"objectif_tomas": True}, complete=True)
        with MondeSanitaire(graine=0, beta=.65, gamma=.15, nombre_agents=12,
                           mode_social="social_v2", objectif_tomas=True,
                           conseil={"mesures": ()}) as monde:
            monde.injecter("Le puits est en cause", identifiant="essai")
            decisions = [e for _ in range(2) for e in monde.avancer()
                         if e["type"] == "decision" and e["habitant"] == "Tomas"]
            self.assertEqual([(e["choix"], e["regle"]) for e in decisions],
                             [("Marché", "R6_tenir_etal"), ("Maison", "R2_prudence")])
            self.assertLess(decisions[0]["objectif_role"]["risque"], monde.SEUIL_ETAL)
            self.assertGreaterEqual(decisions[1]["objectif_role"]["risque"], monde.SEUIL_ETAL)
            tomas = next(h for h in monde.habitants if h.nom == "Tomas")
            monde.lieux_fermes["Marché"] = monde.tour
            self.assertNotEqual(monde._decider(tomas, 0, False)[0], "Marché")
            monde.sante[tomas.id].isole = True
            self.assertEqual(monde._decider(tomas, 0, False)[:2], ("Maison", "R5_isolement"))

    def test_discussions_sanitaires_et_preuves_dans_le_rejeu(self):
        evenements = journal(social=True)
        self.assertEqual(evenements, journal(social=True))
        preuves = [p for e in evenements if e["type"] == "discussion_sociale" for p in e["preuves"]]
        self.assertTrue(any(p["type"] == "rumeur" and p["provenance"] == "essai" for p in preuves))
        symptome = next(p for p in preuves if "observation" in p)
        self.assertTrue(symptome["observation"]["symptome"])
        liens = [e["suite_sociale"] for e in evenements if "suite_sociale" in e]
        self.assertTrue(any(lien["causal"] and "Puits" in lien["destinations_sans"] for lien in liens))
        self.assertTrue(any(lien.get("autres_informations", 0) > 0 for lien in liens))
        aux_ids = {e["habitant"]: e["id"] for e in evenements if e["type"] == "init"}
        for e in evenements:
            e["agent_id"] = aux_ids.get(e["habitant"], e["habitant"])
        verifier([envelopper(e, "social", i) for i, e in enumerate(evenements)], "social")
        reprise = next(e["reprise"] for e in evenements if "reprise" in e)
        ancien_id = reprise["discussion_id"]
        reprise["discussion_id"] = "échange-inexistant"
        with self.assertRaisesRegex(ValueError, "Rappel sans discussion"):
            verifier([envelopper(e, "social", i) for i, e in enumerate(evenements)], "social")
        reprise["discussion_id"] = ancien_id
        symptome["texte"] = "Observation inventée"
        with self.assertRaisesRegex(ValueError, "Preuve sans souvenir"):
            verifier([envelopper(e, "social", i) for i, e in enumerate(evenements)], "social")
