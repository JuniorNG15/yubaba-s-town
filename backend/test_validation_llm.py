import unittest

from validation_llm import evaluer


class ValidationLLMTests(unittest.TestCase):
    def test_aucun_appel_ne_constitue_pas_un_succes(self):
        r = evaluer([])
        self.assertEqual(r['valides'], 0)
        self.assertIsNone(r['taux_exploitable'])

    def test_repli_separe_des_decisions_reelles(self):
        def e(typ, **p):
            return dict(event_type=typ, payload=p)
        events = [e('appel_llm', resultat=dict(ok=True, ms=40, tokens_entree=12, tokens_sortie=8)),
                  e('appel_llm', resultat=dict(ok=False, ms=100, erreur='indisponible')),
                  e('decision', habitant='Ilse', regle='LLM'),
                  e('decision', habitant='Ilse', regle='REPLI_R0_habitude'),
                  e('decision', habitant='Mara', regle='R0_habitude'),
                  e('rag', habitant='Ilse', documents=[{'id': 'D02'}])]
        r = evaluer(events)
        self.assertEqual((r['appels'], r['valides'], r['replis'], r['decisions_llm']), (2, 1, 1, 1))
        self.assertEqual(r['taux_exploitable'], .5)
        self.assertEqual(r['decisions_avec_documents'], 1)


if __name__ == '__main__':
    unittest.main()
