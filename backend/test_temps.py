"""Tests locaux : seul llm.decider est simule ; horloge et threads reels."""
import threading
import time
import unittest
from concurrent.futures import Future
from unittest.mock import Mock, patch

from monde import MAISON
from monde_unifie import MondeUnifie
from temps import MondeTemporel


def reponse(*args, **kw):
    return dict(ok=True, choix=MAISON, raison='decision test', ms=1,
                tokens_entree=7, tokens_sortie=3)


class TempsTests(unittest.TestCase):
    def test_decisions_sur_evenement_dans_les_deux_modes(self):
        for mode in ("synchrone", "asynchrone"):
            with self.subTest(mode=mode), patch("llm.decider", side_effect=reponse) as appel, \
                    MondeTemporel(mode=mode, strategie="hybride", decisions_sur_evenement=True,
                                  infectes_initiaux=0, delai_decision=2,
                                  rythmes={"Ilse": 100}) as monde:
                def avancer_et_appliquer():
                    evts = monde.avancer()
                    tache = monde._taches.get("Ilse")
                    if tache:
                        tache["future"].result(timeout=2)
                        evts += monde.avancer()
                    return [e["motifs_llm"] for e in evts if e["type"] == "appel_llm"]

                self.assertEqual(avancer_et_appliquer(), [["demarrage"]])
                for _ in range(3):
                    self.assertEqual(avancer_et_appliquer(), [])
                appel.assert_called_once()
                monde.c["seuil_fermeture"] = 0
                self.assertEqual(avancer_et_appliquer(), [["fermeture:Marché"]])
                self.assertEqual(appel.call_count, 2)

    def test_evenements_arrives_pendant_un_appel_asynchrone(self):
        liberer = threading.Event()
        commence = threading.Event()

        def lent(*args, **kwargs):
            commence.set()
            if not liberer.wait(timeout=3):
                raise TimeoutError("test : appel non libéré")
            return reponse()

        with patch("llm.decider", side_effect=lent) as appel, MondeTemporel(
                mode="asynchrone", strategie="hybride", decisions_sur_evenement=True,
                delai_decision=3, infectes_initiaux=0, rythmes={"Ilse": 100}) as monde:
            try:
                monde.avancer()
                self.assertTrue(commence.wait(timeout=2))
                monde.injecter("Une nouvelle information")
                monde.avancer()
                monde.c["seuil_fermeture"] = 0
                monde.avancer()
                self.assertEqual(appel.call_count, 1)
            finally:
                liberer.set()
            monde._taches["Ilse"]["future"].result(timeout=2)
            premier = monde.avancer()
            self.assertTrue(any(e.get("motifs_llm") == ["demarrage"]
                                for e in premier if e["type"] == "appel_llm"))
            monde.avancer()
            monde._taches["Ilse"]["future"].result(timeout=2)
            second = monde.avancer()
            self.assertEqual([e["motifs_llm"] for e in second if e["type"] == "appel_llm"],
                             [["fermeture:Marché", "intervention"]])
            self.assertEqual(appel.call_count, 2)

    def test_validation(self):
        for kw in (dict(mode='autre'), dict(secondes_par_tour=True),
                   dict(secondes_par_tour=float('nan')), dict(delai_decision=0),
                   dict(workers=3), dict(workers=True), dict(workers=1.5),
                   dict(rythmes=[]), dict(rythmes={'Ilse': 0}),
                   dict(rythmes={'Ilse': True}), dict(rythmes={'inconnu': 1}),
                   dict(llm_timeout=float('inf'))):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                MondeTemporel(**kw)

    def test_synchrone_regression_regles_et_llm(self):
        with patch('llm.decider', side_effect=reponse):
            for strategie in ('regles', 'hybride'):
                a = MondeUnifie(strategie=strategie)
                with MondeTemporel(strategie=strategie) as b:
                    for _ in range(12):
                        self.assertEqual(a.avancer(), b.avancer())
                        self.assertEqual(a.stats, b.stats)
                        self.assertEqual(a.rng.getstate(), b.rng.getstate())
                        self.assertEqual(a.rng_decision.getstate(), b.rng_decision.getstate())
                        self.assertEqual([h.__dict__ for h in a.habitants],
                                         [h.__dict__ for h in b.habitants])
                    self.assertIsNone(b._executor)

    def test_rythmes_et_cadence_reels(self):
        with MondeTemporel(mode='asynchrone', secondes_par_tour=.01,
                           rythmes={'Ilse': 4}) as m:
            debut = time.monotonic()
            for _ in range(7):
                m.avancer()
            self.assertGreaterEqual(time.monotonic() - debut, .06)
            for h in m.habitants:
                self.assertEqual([d['tour'] for d in h.historique_decisions],
                                 list(range(1, 8, m.rythmes[h.nom])))

    def test_latence_snapshot_documents_et_merge_unique(self):
        entre, liberer = threading.Event(), threading.Event()
        questions = []

        def lent(systeme, question, options, **kw):
            questions.append((question, kw))
            entre.set()
            liberer.wait(1)
            time.sleep(.03)
            return reponse()

        with patch('llm.decider', side_effect=lent), MondeTemporel(
                mode='asynchrone', strategie='hybride', secondes_par_tour=.005,
                delai_decision=1, llm_timeout=.4, rythmes={'Ilse': 100}) as m:
            doc = dict(id='present', jour=1, source='test', contenu='CONTENU_PRESENT')
            futur = dict(id='futur', jour=99, source='test', contenu='CONTENU_FUTUR')
            m.documents_decision['Ilse'] = [dict(doc=doc), dict(doc=futur)]
            debut = time.monotonic()
            evts = m.avancer()
            self.assertLess(time.monotonic() - debut, .15)
            self.assertFalse(any(e['type'] == 'appel_llm' for e in evts))
            self.assertTrue(entre.wait(.5))
            self.assertEqual(m.stats['appels'], 0)
            doc['contenu'] = 'CONTENU_MODIFIE'
            m.documents_decision['Ilse'].append(dict(doc=dict(futur, contenu='NOUVEAU')))
            h = next(h for h in m.habitants if h.nom == 'Ilse')
            h.se_souvenir(m.tour, 'document', 'SOUVENIR_FUTUR', 3)
            for _ in range(3):
                m.avancer()
            self.assertFalse(h.historique_decisions)
            liberer.set()
            m._taches['Ilse']['future'].result(timeout=1)
            evts = m.avancer()
            appels = [e for e in evts if e['type'] == 'appel_llm']
            self.assertEqual(len(appels), 1)
            self.assertEqual(appels[0]['documents'], ['present'])
            self.assertEqual(m.stats['appels'], 1)
            self.assertEqual(m.stats['tokens_entree'], 7)
            self.assertEqual(h.decision['information_cutoff_tour'], 1)
            self.assertGreater(h.decision['processing_seconds'], .03)
            self.assertGreater(h.decision['tour'], 1)
            q, kw = questions[0]
            self.assertIn('CONTENU_PRESENT', q)
            for texte in ('CONTENU_FUTUR', 'CONTENU_MODIFIE', 'NOUVEAU', 'SOUVENIR_FUTUR'):
                self.assertNotIn(texte, q)
            self.assertEqual(kw['timeout'], .4)
            self.assertFalse(any(e['type'] == 'appel_llm' for e in m.avancer()))

    def test_timeout_borne_pas_de_double_appel_et_close(self):
        liberer = threading.Event()
        actifs, maximum = [0], [0]
        verrou = threading.Lock()

        def bloque(*args, **kw):
            with verrou:
                actifs[0] += 1
                maximum[0] = max(maximum[0], actifs[0])
            liberer.wait(2)
            with verrou:
                actifs[0] -= 1
            return reponse()

        m = MondeTemporel(mode='asynchrone', strategie='hybride',
                          agents_llm=('Ilse', 'Mara', 'Oren'),
                          secondes_par_tour=.005, delai_decision=.015,
                          rythmes={'Ilse': 1, 'Mara': 1, 'Oren': 1})
        try:
            with patch('llm.decider', side_effect=bloque) as appel:
                evts = []
                for _ in range(10):
                    evts.extend(m.avancer())
                    self.assertLessEqual(len(m._taches), 2)
                self.assertEqual(appel.call_count, 2)
                self.assertEqual(maximum[0], 2)
                erreurs = [e for e in evts if e.get('categorie') == 'delai_depasse']
                self.assertEqual(len(erreurs), 2)
                self.assertEqual(m.stats_temps['delais_depasses'], 2)
                self.assertEqual(m.stats_temps['violations'], 0)
                self.assertEqual(m.stats['appels'], 0)
                liberer.set()
                for t in m._taches.values():
                    t['future'].result(timeout=1)
                evts = m.avancer()
                self.assertEqual(m.stats_temps['ignores'], 2)
                self.assertFalse(any(e['type'] == 'appel_llm' for e in evts))
                self.assertEqual(m.stats_temps['abandonnees'], 2)
                self.assertEqual(m.stats_temps['reponses_tardives'], 2)
                self.assertEqual(m.stats_temps['tardives_ms'], 2)
                self.assertEqual(m.stats_temps['tardives_tokens_entree'], 14)
                self.assertEqual(m.stats_temps['tardives_tokens_sortie'], 6)
                # Un nouveau travail peut partir seulement apres liberation.
                liberer.clear()
                m.avancer()
                debut = time.monotonic()
                m.close(timeout=.01)
                self.assertLess(time.monotonic() - debut, .15)
                m.close()
                with self.assertRaises(RuntimeError):
                    m.avancer()
        finally:
            liberer.set()
            m.close(0)

    def test_arret_distingue_taches_et_ne_recompte_pas_expirations(self):
        m = MondeTemporel(mode='asynchrone')
        attente, active, terminee = Future(), Future(), Future()
        active.set_running_or_notify_cancel()
        debut = time.monotonic()
        terminee.set_result((None, m, None, debut, 0))
        m._executor = Mock()
        m._taches = {
            'Mara': dict(future=attente, debut=debut, expire=False),
            'Ilse': dict(future=active, debut=debut, expire=True),
            'Tomas': dict(future=terminee, debut=debut, expire=False),
        }
        m.stats_temps['abandonnees'] = 1
        m.close(0)
        m.close(0)
        self.assertEqual([m.stats_temps[k] for k in
                          ('arret_annulees', 'arret_en_cours', 'arret_terminees', 'abandonnees')],
                         [1, 1, 1, 3])
        active.set_result(None)

    def test_exception_et_fermeture_lieu_pendant_appel(self):
        def echoue(*args, **kw):
            raise RuntimeError('panne test')

        for effet in (echoue, lambda *a, **kw: dict(reponse(), choix='Atelier')):
            with patch('llm.decider', side_effect=effet), MondeTemporel(
                    mode='asynchrone', strategie='hybride', delai_decision=1,
                    conseil={'mesures': ()}, rythmes={'Ilse': 100}) as m:
                m.avancer()
                m._taches['Ilse']['future'].result(timeout=1)
                m.lieux_fermes['Atelier'] = 1
                evts = m.avancer()
                h = next(h for h in m.habitants if h.nom == 'Ilse')
                self.assertNotEqual(h.lieu, 'Atelier')
                if effet is echoue:
                    self.assertTrue(any(e.get('categorie') == 'exception' for e in evts))

    def test_snapshot_profond_sans_ordonnanceur(self):
        with MondeTemporel(mode='asynchrone') as m:
            m.avancer()
            clone = m._snapshot(1)
            self.assertIs(type(clone), MondeUnifie)
            self.assertNotIn('_executor', clone.__dict__)
            self.assertNotIn('_taches', clone.__dict__)
            m.habitants[0].memoire.append(dict(detail='futur'))
            m.habitants[0].habituels.append('lieu futur')
            m.lieux_fermes['lieu futur'] = 2
            m.historique_infectes.append(999)
            self.assertNotIn('lieu futur', clone.habitants[0].habituels)
            self.assertNotIn('lieu futur', clone.lieux_fermes)
            self.assertNotEqual(m.habitants[0].memoire, clone.habitants[0].memoire)
            self.assertNotEqual(m.historique_infectes, clone.historique_infectes)

    def test_fin_reelle_avant_deadline_tick_tardif(self):
        with patch('llm.decider', side_effect=reponse), MondeTemporel(
                mode='asynchrone', strategie='hybride', delai_decision=.1,
                secondes_par_tour=.005, rythmes={'Ilse': 100}) as m:
            m.avancer()
            m._taches['Ilse']['future'].result(timeout=1)
            time.sleep(.12)
            evts = m.avancer()
            self.assertEqual(m.stats_temps['violations'], 0)
            self.assertEqual(m.stats_temps['appliques'], 1)
            self.assertTrue(any(e['type'] == 'appel_llm' for e in evts))


if __name__ == '__main__':
    unittest.main()
