"""Tests sans broker : journal durable et contrat de livraison Kafka."""
import contextlib
import copy
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError

if __package__:
    from .contrat import envelopper
    from .stockage import Store
    from . import rejeu
else:
    from contrat import envelopper
    from stockage import Store
    import rejeu


def exemple():
    donnees = [
        (0, 'a', 'init', {'etat': 'S', 'lieu': 'Maison'}),
        (0, 'b', 'init', {'etat': 'I', 'lieu': 'Marché'}),
        (0, 'Monde', 'indicateurs', {'S': 1, 'I': 1, 'R': 0}),
        (0, 'Monde', 'tour_fin', {}),
        (1, 'a', 'deplacement', {'de': 'Maison', 'vers': 'Marché'}),
        (1, 'a', 'contamination', {}),
        (1, 'b', 'guerison', {}),
        (1, 'a', 'croyance', {'cible': 'contact', 'valeur': 0.8}),
        (1, 'a', 'confiance', {'valeur': 0.7}),
        (1, 'a', 'souvenir', {'genre': 'document', 'detail': 'preuve'}),
        (1, 'a', 'decision', {'choix': 'Marché'}),
        (1, 'a', 'conversation', {'avec': 'b', 'message': 'puits', 'accepte': False,
                                  'interlocuteur_id': 'b', 'accord_initial': False,
                                  'confiance_avant': 0.35, 'confiance_apres': 0.30,
                                  'texte': 'La fièvre pourrait venir du puits.',
                                  'reponse': 'Je doute. Mara semblait malade à l’atelier.'}),
        (1, 'a', 'rag', {'documents': [{'id': 'doc1', 'score': 0.9}]}),
        (1, 'Monde', 'indicateurs', {'S': 0, 'I': 1, 'R': 1}),
        (1, 'Monde', 'tour_fin', {}),
        (1, 'Monde', 'run_fin', {'sir': {'S': 0, 'I': 1, 'R': 1},
                                  'comptes': {'S': 0, 'I': 1, 'R': 1}}),
    ]
    return [envelopper(dict(tour=t, habitant=a, type=typ, **p), 'run', i)
            for i, (t, a, typ, p) in enumerate(donnees)]


class StockageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'journal.sqlite'
        self.events = exemple()

    def remplir(self):
        with Store(self.db) as store:
            store.commencer_run('run', {'graine': 42})
            for e in self.events:
                self.assertTrue(store.enregistrer(e))

    def test_restart_projection_et_sources(self):
        with Store(self.db) as store:
            store.commencer_run('run', {'graine': 42})
            for e in self.events[:6]:
                store.enregistrer(e)
        with Store(self.db) as store:
            store.commencer_run('run', {'graine': 42})
            for e in self.events[6:]:
                store.enregistrer(e)
            self.assertEqual(store.evenements('run'), self.events)
            state = json.loads(store.conn.execute("SELECT state FROM current_agents WHERE agent_id='a'").fetchone()[0])
            self.assertEqual((state['etat'], state['lieu'], state['confiance'], state['croyance_contact']), ('I', 'Marché', 0.7, 0.8))
            for table in ('memories', 'decisions', 'retrievals'):
                self.assertEqual(store.conn.execute(f'SELECT count(*) FROM {table}').fetchone()[0], 1)
            for metric, sources in ((2, self.events[:2]), (13, [self.events[2]] + self.events[4:13])):
                for name in 'SIR':
                    rows = store.conn.execute('''SELECT e.event_id FROM metric_sources s
                        JOIN events e ON e.event_id=s.source_event_id
                        WHERE metric_event_id=? AND metric_name=? ORDER BY e.sequence''',
                        (self.events[metric]['event_id'], name)).fetchall()
                    self.assertEqual([r[0] for r in rows], [e['event_id'] for e in sources])

    def test_sources_incluent_etat_initial(self):
        self.remplir()
        with Store(self.db) as store:
            ids = {e['event_id'] for e in store.sources_indicateur(self.events[13]['event_id'], 'I')}
            self.assertIn(self.events[0]['event_id'], ids)
            self.assertIn(self.events[1]['event_id'], ids)
            self.assertIn(self.events[5]['event_id'], ids)
            self.assertNotIn(self.events[-1]['event_id'], ids)

    def test_duplicates_et_conflits_atomiques(self):
        self.remplir()
        with Store(self.db) as store:
            for e in self.events:
                self.assertFalse(store.enregistrer(e))
            with self.assertRaises(ValueError):
                store.commencer_run('run', {'graine': 43})
            for changement in ({'event_id': 'autre'}, {'processed_at': '2026-01-01T00:00:00Z'}, {'schema_version': 2}):
                e = dict(self.events[0], **changement)
                with self.assertRaises(ValueError):
                    store.enregistrer(e)
            self.assertEqual(len(store.evenements('run')), len(self.events))
            self.assertEqual(store.conn.execute('SELECT count(*) FROM memories').fetchone()[0], 1)

    def test_rollback_projection(self):
        with Store(self.db) as store:
            store.commencer_run('run', {})
            store.enregistrer(self.events[0])
            mauvais = envelopper(dict(tour=1, habitant='a', type='guerison'), 'run', 1)
            with self.assertRaises(ValueError):
                store.enregistrer(mauvais)
            self.assertEqual(store.evenements('run'), self.events[:1])

    def producteur(self):
        p = Mock()
        p.list_topics.return_value = SimpleNamespace(topics={'topic': SimpleNamespace(error=None, partitions={0: None})})
        p.flush.return_value = 0
        p.produce.side_effect = lambda *a, **kw: kw['callback'](None, None)
        return p

    def test_rejeu_equivalence_et_source_inchangee(self):
        self.remplir()
        avant = self.db.read_bytes()
        events = rejeu.charger(self.db, 'run')
        p = self.producteur()
        resume = rejeu.publier(events, 'run', 'topic', 'broker', lambda config: p)
        self.assertEqual(resume['sir'], {'S': 0, 'I': 1, 'R': 1})
        copies = [json.loads(c.kwargs['value']) for c in p.produce.call_args_list]
        self.assertEqual(copies, self.events)
        autre = Path(self.tmp.name) / 'copie.sqlite'
        with Store(autre) as store:
            store.commencer_run('run', {'graine': 42})
            for e in copies:
                store.enregistrer(e)
        with contextlib.closing(sqlite3.connect(self.db)) as a, contextlib.closing(sqlite3.connect(autre)) as b:
            for table in ('events', 'current_agents', 'memories', 'metrics', 'metric_sources', 'decisions', 'retrievals'):
                self.assertEqual(a.execute(f'SELECT * FROM {table} ORDER BY 1, 2').fetchall(), b.execute(f'SELECT * FROM {table} ORDER BY 1, 2').fetchall())
        self.assertEqual(self.db.read_bytes(), avant)

    def test_producteur_affectations_et_rejeu(self):
        import llm
        import producteur_monde

        petit = "qwen2.5:0.5b-instruct"
        grand = "qwen2.5:7b-instruct"
        affectations = {"corvale-001": "regles", "corvale-002": petit, "corvale-003": grand}
        config = Path(self.tmp.name) / "demo.json"
        avancer = producteur_monde.MondeTemporel.avancer

        def avancer_et_attendre(monde):
            evenements = avancer(monde)
            for tache in monde._taches.values():
                tache["future"].result(timeout=2)
            return evenements

        def ollama(requete, **kwargs):
            corps = json.loads(requete.data)
            if corps["model"] == grand:
                erreur = HTTPError(requete.full_url, 404, "modèle indisponible", None, io.BytesIO())
                erreur.close()
                raise erreur
            contenu = json.dumps({"choix": "Maison", "raison": "Prudence"})
            return io.BytesIO(json.dumps({"message": {"content": contenu}}).encode())

        for mode in ("synchrone", "asynchrone"):
            with self.subTest(mode=mode):
                config.write_text(json.dumps(dict(
                    affectations=affectations, mode=mode, tours=4, pause=0,
                    politique="aucune", delai_decision=5, rythmes={"Tomas": 1, "Ilse": 1},
                )), encoding="utf-8")
                argv = ["producteur_monde", "--config", str(config), "--db", str(self.db),
                        "--run-id", mode, "--topic", "topic"]
                producteur = self.producteur()
                with contextlib.chdir(self.tmp.name), contextlib.redirect_stdout(io.StringIO()), \
                        patch.object(sys, "argv", argv), \
                        patch.object(producteur_monde, "Producer", return_value=producteur), \
                        patch.object(producteur_monde.MondeTemporel, "avancer", avancer_et_attendre), \
                        patch.object(llm.urllib.request, "urlopen", side_effect=ollama) as http:
                    producteur_monde.main()
                requetes = [json.loads(c.args[0].data) for c in http.call_args_list]
                modeles_par_habitant = {(r["messages"][0]["content"].split()[2].rstrip(","), r["model"])
                                       for r in requetes}
                self.assertEqual(modeles_par_habitant, {("Tomas", petit), ("Ilse", grand)})
                self.assertEqual(sum(r["model"] == grand for r in requetes), 1)
                self.assertGreater(sum(r["model"] == petit for r in requetes), 1)

                events = rejeu.charger(self.db, mode)
                self.assertIn("arret_en_cours", events[-1]["payload"]["temporel"])
                init = [e for e in events if e["event_type"] == "init"]
                self.assertEqual([e["modele_prevu"] for e in init[:3]], [None, petit, grand])
                with contextlib.closing(sqlite3.connect(self.db)) as conn:
                    archive = json.loads(conn.execute("SELECT config FROM runs WHERE run_id=?", (mode,)).fetchone()[0])
                self.assertEqual(archive["affectations"], affectations)
                self.assertEqual(len(archive["affectations_effectives"]), 7)
                self.assertTrue(any(e["event_type"] == "erreur_technique"
                                    and e["agent_id"] == "corvale-003"
                                    and e["modele"] == grand for e in events))
                self.assertTrue(any(e["event_type"] == "decision"
                                    and e["agent_id"] == "corvale-003"
                                    and e["modele_prevu"] == grand
                                    and e["regle"].startswith("REPLI_") for e in events))
                replay = self.producteur()
                with patch.object(llm.urllib.request, "urlopen") as http:
                    rejeu.publier(events, mode, "topic", "broker", lambda _: replay)
                    http.assert_not_called()
                self.assertEqual([json.loads(c.kwargs["value"]) for c in replay.produce.call_args_list], events)

    def test_bilan_fermeture_du_marche_et_rejeu(self):
        import producteur_monde

        config = Path(self.tmp.name) / "economie.json"
        config.write_text(json.dumps(dict(
            economie_fermetures=True, beta=0, gamma=1, delai_bulletin=0,
            tours=4, pause=0, politique="marche_test",
        )), encoding="utf-8")
        argv = ["producteur_monde", "--config", str(config), "--db", str(self.db),
                "--run-id", "economie", "--topic", "topic"]
        original = self.producteur()
        with contextlib.chdir(self.tmp.name), contextlib.redirect_stdout(io.StringIO()), \
                patch.object(sys, "argv", argv), \
                patch.dict(producteur_monde.POLITIQUES, {"marche_test": {"duree_min": 3}}), \
                patch.object(producteur_monde, "Producer", return_value=original):
            producteur_monde.main()
        archives = rejeu.charger(self.db, "economie")
        pertes = [e for e in archives if e["event_type"] == "manque_a_gagner"]
        self.assertEqual([(e["tour"], e["habitant"], e["perte"], e["cumul"]) for e in pertes],
                         [(1, "Tomas", 1, 1), (2, "Tomas", 1, 2), (3, "Tomas", 1, 3)])
        self.assertTrue(any(e.get("action") == "reouverture" and e["tour"] == 4 for e in archives))
        producteur = self.producteur()
        bilan = rejeu.publier(archives, "economie", "topic", "broker", lambda _: producteur)
        self.assertEqual(bilan["manque_a_gagner_total"], 3)
        self.assertEqual(bilan["manque_a_gagner_par_habitant"], {pertes[0]["agent_id"]: 3})
        self.assertEqual([json.loads(c.kwargs["value"]) for c in producteur.produce.call_args_list],
                         [json.loads(c.kwargs["value"]) for c in original.produce.call_args_list])

    def test_validation_avant_kafka(self):
        for changement in ('fin', 'trou', 'sir', 'transition'):
            events = copy.deepcopy(self.events)
            if changement == 'fin':
                events.pop()
            elif changement == 'trou':
                events.pop(4)
            elif changement == 'sir':
                events[-1]['payload']['sir']['I'] = 99
            else:
                events[0]['etat'] = events[0]['payload']['etat'] = 'R'
            factory = Mock()
            with self.subTest(changement=changement), self.assertRaises(ValueError):
                rejeu.publier(events, 'run', 'topic', 'broker', factory)
            factory.assert_not_called()

    def test_erreurs_livraison(self):
        for mode in ('callback', 'flush', 'exception'):
            p = self.producteur()
            if mode == 'callback':
                p.produce.side_effect = lambda *a, **kw: kw['callback']('erreur', None)
            elif mode == 'flush':
                p.flush.return_value = 1
            else:
                p.produce.side_effect = RuntimeError('indisponible')
            with self.subTest(mode=mode), self.assertRaises(RuntimeError):
                rejeu.publier(self.events, 'run', 'topic', 'broker', lambda config: p)

    def test_cli_verifier_json_sans_kafka_et_erreur_non_zero(self):
        self.remplir()
        sortie = io.StringIO()
        with patch.object(rejeu, 'publier', side_effect=AssertionError('Kafka interdit')), contextlib.redirect_stdout(sortie):
            code = rejeu.main(['--db', str(self.db), '--run-id', 'run', '--verifier'])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(sortie.getvalue())['evenements'], len(self.events))
        with patch.object(rejeu, 'publier', side_effect=RuntimeError('livraison')), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rejeu.main(['--db', str(self.db), '--run-id', 'run']), 1)
        absent = Path(self.tmp.name) / 'absent.sqlite'
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rejeu.main(['--db', str(absent), '--run-id', 'run', '--verifier']), 1)
        self.assertFalse(absent.exists())


if __name__ == '__main__':
    unittest.main()
