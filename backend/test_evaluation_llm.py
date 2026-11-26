"""Contrôles des mesures sur les journaux de campagne."""
import unittest

from contrat import envelopper
from evaluation_llm import analyser


class EvaluationTests(unittest.TestCase):
    def events(self):
        rows = [dict(tour=0, habitant='Ilse', type='init', etat='S'),
                dict(tour=0, habitant='Monde', type='indicateurs',
                     S=1, I=0, R=0, accord=1, exactitude=0),
                dict(tour=0, habitant='Monde', type='tour_fin'),
                dict(tour=1, habitant='Ilse', type='appel_llm',
                     resultat=dict(ok=False, categorie='delai_depasse', ms=120000)),
                dict(tour=1, habitant='Ilse', type='decision', regle='REPLI_MAISON'),
                dict(tour=1, habitant='Monde', type='indicateurs',
                     S=1, I=0, R=0, accord=1, exactitude=1),
                dict(tour=1, habitant='Monde', type='tour_fin'),
                dict(tour=1, habitant='Monde', type='run_fin', sir=dict(S=1, I=0, R=0))]
        return [envelopper(row, 'test', i) for i, row in enumerate(rows)]

    def test_failure_is_not_valid_llm(self):
        r = analyser(self.events(), dict(tours=1, nombre_agents=1))
        self.assertEqual(r['bilan']['valides'], 0)
        self.assertEqual(r['bilan']['replis'], 1)
        self.assertEqual(r['erreurs'], dict(delai_depasse=1))
        self.assertEqual(r['latences_ms'], [120000])
        self.assertEqual(r['infectes_cumules'], 0)
        self.assertEqual(r['exactitude_finale'], 1)

    def test_missing_turn_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Trajectoire incomplète'):
            analyser(self.events(), dict(tours=2, nombre_agents=1))

    def test_inconsistent_sir_rejected(self):
        rows = self.events()
        rows[-1] = envelopper(dict(tour=1, habitant='Monde', type='run_fin',
                                  sir=dict(S=0, I=1, R=0)), 'test', len(rows)-1)
        with self.assertRaisesRegex(ValueError, 'SIR final'):
            analyser(rows, dict(tours=1, nombre_agents=1))


if __name__ == '__main__':
    unittest.main()
