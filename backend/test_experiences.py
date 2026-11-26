"""Statistiques et expériences réelles ; mocks réservés aux gardes LLM."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import experiences as e
from monde_unifie import MondeUnifie


class ExperiencesTests(unittest.TestCase):
    def test_statistiques(self):
        s = e.statistiques([0, 1, 2, 3, 4])
        self.assertEqual((s['moyenne'], s['q1'], s['mediane'], s['q3'], s['min'], s['max']),
                         (2, 1, 2, 3, 0, 4))
        self.assertAlmostEqual(s['ecart_type'], 2 ** .5)
        self.assertIsNone(e.statistiques([])['moyenne'])
        self.assertEqual(e.statistiques([8])['ecart_type'], 0)
        self.assertEqual(e.statistiques([0, 10])['q1'], 2.5)

    def test_verite_separee_consensus(self):
        m = MondeUnifie()
        for h in m.habitants:
            h.croyance_puits, h.croyance_contact = 1, 0
        p = e.observer(m)
        self.assertEqual(p['accord'], 1)
        self.assertEqual(p['exactitude'], 0)
        self.assertEqual(p['contexte_commun'], 0)

    def test_reproductibilite_regles_et_injections(self):
        with patch('llm.decider', side_effect=AssertionError('appel interdit')), \
                patch('llm.modeles', side_effect=AssertionError('sondage interdit')):
            for rag in (False, True):
                for tour in (None, 3, 10, 20):
                    a = e.executer(4, rag=rag, dementi=tour)
                    b = e.executer(4, rag=rag, dementi=tour)
                    a.pop('technique')
                    b.pop('technique')
                    self.assertEqual(a, b)
                    self.assertEqual([i['tour'] for i in a['injections']], [] if tour is None else [tour])
                    if tour:
                        self.assertEqual(a['injections'][0]['valeur'], 0)
                        self.assertEqual(a['injections'][0]['source'], 'Dispensaire')
                    self.assertEqual(a['resume']['appels'], 0)
                    self.assertFalse(a['preuve_llm'])

    def test_pic_initial_et_charge_100_40(self):
        r = e.executer(0, nombre_agents=100, beta=0, gamma=1)
        self.assertEqual(len(r['courbe']), 41)
        self.assertEqual(r['resume']['pic'], 2)
        self.assertEqual(r['resume']['moment_pic'], 0)
        self.assertEqual(r['resume']['decisions'], 4000)
        self.assertTrue(all(sum(p[k] for k in 'SIR') == 100 for p in r['courbe']))
        r = e.executer(0, nombre_agents=100)
        self.assertEqual(r['resume']['pic'], max(p['I'] for p in r['courbe']))

    def test_garde_llm_et_cli(self):
        for noms in (None, [], ['autre-modele']):
            with patch('llm.modeles', return_value=noms), patch('experiences.executer') as run:
                with self.assertRaises(SystemExit) as erreur:
                    e.main(['--avec-llm'])
                self.assertNotEqual(erreur.exception.code, 0)
                run.assert_not_called()
        for args in (['--graines', '4'], ['--tours', '19']):
            with self.assertRaises(SystemExit):
                e.main(args)

    def test_exports_apparies_et_svg(self):
        resultats = [e.executer(g, tours=20, dementi=t) for t in (None, 3, 10, 20)
                     for g in range(5)]
        with tempfile.TemporaryDirectory() as d:
            rapport = e.exporter(resultats, d, 20)
            lu = json.loads((Path(d) / 'rapport.json').read_text(encoding='utf-8'))
            self.assertEqual(len(lu['individus']), 20)
            for groupe in rapport['groupes'].values():
                self.assertEqual(groupe['graines'], list(range(5)))
                self.assertEqual(groupe['resume']['pic']['n'], 5)
                self.assertEqual(groupe['courbe'][0]['tour'], 0)
            for svg in Path(d).glob('*.svg'):
                self.assertEqual(ElementTree.parse(svg).getroot().tag,
                                 '{http://www.w3.org/2000/svg}svg')
            self.assertEqual(len(list(Path(d).glob('*.svg'))), 4)
            self.assertTrue((Path(d) / 'trajectoires.csv').exists())


if __name__ == '__main__':
    unittest.main()
