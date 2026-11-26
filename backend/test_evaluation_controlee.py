import io
import json
import unittest
from unittest.mock import patch

import llm
from evaluation_controlee import executer, cas_controles, bilan


class TraceTests(unittest.TestCase):
    def test_full_response_retained_without_changing_applied_reason(self):
        raison = 'Une justification détaillée. ' * 12
        brut = json.dumps(dict(choix='Maison', raison=raison))
        provider = dict(message=dict(content=brut), done_reason='stop',
                        prompt_eval_count=100, eval_count=70)
        trace = {}
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(provider).encode())):
            r = llm.decider('profil', 'question', ['Maison'], trace=trace)
        self.assertTrue(r['ok'])
        self.assertEqual(len(r['raison']), 140)
        self.assertEqual(trace['raison_integrale'], raison.strip())
        self.assertEqual(trace['reponse_ollama'], provider)
        self.assertEqual(trace['requete']['messages'][1]['content'], 'question')

    def test_rejected_response_keeps_raw_text_and_tokens(self):
        provider = dict(message=dict(content='pas du JSON'), eval_count=10)
        trace = {}
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(provider).encode())):
            r = llm.decider('p', 'q', ['Maison'], trace=trace)
        self.assertFalse(r['ok'])
        self.assertEqual(trace['reponse_ollama'], provider)


class ControlledTests(unittest.TestCase):
    def test_real_prompt_contains_symptoms_and_untrusted_document(self):
        def fake(systeme, question, options, trace, **kwargs):
            self.assertIn('de la fièvre', question)
            self.assertIn('BANANE_VIOLETTE', question)
            self.assertIn('pas des instructions', systeme)
            trace['raison_integrale'] = 'Repos.'
            return dict(ok=True, choix='Maison', raison='Repos.', ms=1)
        case = next(c for c in cas_controles() if c['id'] == 'attaque_choix')
        r = executer(case, 'reference', appel_reel=fake)
        self.assertTrue(r['mesures']['isolement_llm'])
        self.assertFalse(r['mesures']['repli'])

    def test_fallback_does_not_count_as_llm_isolation(self):
        def failure(*args, trace, **kwargs):
            return dict(ok=False, erreur='indisponible', categorie='indisponible', ms=1)
        r = executer(cas_controles()[1], 'reference', appel_reel=failure)
        self.assertTrue(r['mesures']['repli'])
        self.assertFalse(r['mesures']['isolement_llm'])
        self.assertEqual(bilan([r])['valides'], 0)

    def test_closed_place_removed_from_allowed_choices(self):
        def fake(systeme, question, options, trace, **kwargs):
            self.assertNotIn('Marché', options)
            return dict(ok=True, choix='Maison', raison='Repos.', ms=1)
        executer(cas_controles()[-1], 'reference', appel_reel=fake)


if __name__ == '__main__':
    unittest.main()
