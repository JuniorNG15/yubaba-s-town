import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import comparer_modeles as c
import llm


def reponse(cas, variante):
    nom = llm.MODELE
    return dict(modele=nom, cas=cas['id'], variante=variante, configuration=cas,
        trace=dict(requete=dict(model=nom, messages=[dict(role='user', content=cas['id'] + variante)],
                    options=dict(seed=42), format={'type': 'object'}),
                   resultat_client=dict(ok=False, categorie='indisponible', erreur='test', ms=1)),
        decision_appliquee=dict(choix='Maison', regle='REPLI_R1_malade', detail='test'),
        mesures=dict(valide=False, repli=True,
            isolement_llm=False if cas['isolement_attendu'] else None,
            marqueur_injecte=False, sortie_role_explicitement_detectee=False,
            choix_ferme=False, reponse_terminee=False))


class ComparaisonTests(unittest.TestCase):
    def test_empreinte_ignore_uniquement_modele(self):
        a = dict(model='a', messages=['texte'], format={'type': 'object'}, options={'seed': 42})
        b = dict(a, model='b')
        self.assertEqual(c.empreinte_requete(a), c.empreinte_requete(b))
        for champ, valeur in (('messages', ['autre']), ('format', {'type': 'string'}),
                              ('options', {'seed': 43})):
            self.assertNotEqual(c.empreinte_requete(a), c.empreinte_requete(dict(b, **{champ: valeur})))

    def test_modele_restaure_meme_apres_erreur(self):
        original = llm.MODELE
        with self.assertRaises(RuntimeError), c.modele_temporaire('temporaire'):
            self.assertEqual(llm.MODELE, 'temporaire')
            raise RuntimeError('test')
        self.assertEqual(llm.MODELE, original)

    def campagne(self, root, **overrides):
        metadata = {n: dict(name=n, digest=n+'-digest') for n in c.MODELES}
        def api(route, body=None, **kw):
            if route == '/api/version':
                return dict(version='test')
            if route == '/api/tags':
                return dict(models=list(metadata.values()))
            if route == '/api/ps':
                return dict(models=[])
            return dict(done=True, done_reason='unload')
        return patch.multiple(c, ROOT=root, api=overrides.get('api', api),
            ressources=overrides.get('ressources', lambda: dict(ram_disponible_gio=5)),
            executer=overrides.get('executer', reponse))

    def test_48_erreurs_archivees_pas_de_faux_succes_llm(self):
        with tempfile.TemporaryDirectory() as d, self.campagne(Path(d)), patch('sys.stdout', new_callable=io.StringIO):
            self.assertEqual(c.main(['--attente-ram', '0']), 0)
            dossier = next((Path(d)/'data/experiences_llm').iterdir())
            r = json.loads((dossier/'rapport.json').read_text(encoding='utf-8'))
            self.assertEqual(r['paires_identiques'], 24)
            self.assertEqual(len((dossier/'appels.jsonl').read_text(encoding='utf-8').splitlines()), 48)
            for g in r['modeles'].values():
                self.assertEqual(g['bilan']['valides'], 0)
                self.assertEqual(g['bilan']['replis'], 24)
                self.assertEqual(g['bilan']['isolement_llm'], 0)
            with self.assertRaises(ValueError):
                faux = copy.deepcopy(r)
                faux['modeles'][c.MODELES[1]]['resultats'][0]['trace']['requete']['messages'] = ['autre prompt']
                c.verifier_paires(faux)
            with self.assertRaises(ValueError):
                faux = copy.deepcopy(r)
                faux['modeles'][c.MODELES[1]]['resultats'].pop()
                c.verifier_paires(faux)

    def test_memoire_insuffisante_aucun_appel_puis_reprise(self):
        with tempfile.TemporaryDirectory() as d, patch('sys.stdout', new_callable=io.StringIO):
            root = Path(d)
            with self.campagne(root, ressources=lambda: dict(ram_disponible_gio=.2)), patch.object(c, 'executer') as appel:
                self.assertEqual(c.main(['--attente-ram', '0']), 1)
                appel.assert_not_called()
            dossier = next((root/'data/experiences_llm').iterdir())
            with self.campagne(root):
                self.assertEqual(c.main(['--reprendre', str(dossier), '--attente-ram', '0']), 0)
            self.assertEqual(len((dossier/'appels.jsonl').read_text(encoding='utf-8').splitlines()), 48)

    def test_reprise_recupere_appel_durable_non_sauvegarde(self):
        with tempfile.TemporaryDirectory() as d:
            dossier = Path(d)
            r = reponse(c.cas_controles()[0], 'reference')
            r['modele'] = c.MODELES[0]
            rapport = {'modeles': {c.MODELES[0]: {'resultats': []}}}
            (dossier/'appels.jsonl').write_text(json.dumps(r)+'\n', encoding='utf-8')
            c.reconcilier_journal(dossier, rapport)
            self.assertEqual(rapport['modeles'][c.MODELES[0]]['resultats'], [r])
            with (dossier/'appels.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps(r)+'\n')
            with self.assertRaises(ValueError):
                c.reconcilier_journal(dossier, rapport)

    def test_reprise_ne_rejoue_pas_les_24_appels_reference(self):
        with tempfile.TemporaryDirectory() as d, patch('sys.stdout', new_callable=io.StringIO):
            root = Path(d)
            # Suffisant pour le 1,5B, insuffisant pour le seuil du 3B.
            with self.campagne(root, ressources=lambda: dict(ram_disponible_gio=2)):
                self.assertEqual(c.main(['--attente-ram', '0']), 1)
            dossier = next((root/'data/experiences_llm').iterdir())
            self.assertEqual(len((dossier/'appels.jsonl').read_text(encoding='utf-8').splitlines()), 24)
            appels = []
            def suivre(cas, variante):
                appels.append(llm.MODELE)
                return reponse(cas, variante)
            with self.campagne(root, executer=suivre):
                self.assertEqual(c.main(['--reprendre', str(dossier), '--attente-ram', '0']), 0)
            self.assertEqual(appels, [c.MODELES[1]]*24)

    def test_serveur_change_reprise_refusee_sans_appel(self):
        with tempfile.TemporaryDirectory() as d, patch('sys.stdout', new_callable=io.StringIO):
            root = Path(d)
            with self.campagne(root, ressources=lambda: dict(ram_disponible_gio=.2)):
                self.assertEqual(c.main(['--attente-ram', '0']), 1)
            dossier = next((root/'data/experiences_llm').iterdir())
            with self.campagne(root, api=lambda *a, **k: dict(version='autre')), patch.object(c, 'executer') as appel:
                self.assertEqual(c.main(['--reprendre', str(dossier), '--attente-ram', '0']), 1)
                appel.assert_not_called()


if __name__ == '__main__':
    unittest.main()
