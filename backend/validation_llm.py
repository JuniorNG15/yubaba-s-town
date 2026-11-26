"""Validation courte d'un vrai LLM, puis du moteur hybride via Kafka et SQLite.

Depuis la racine : python backend/validation_llm.py
Prérequis : Ollama actif, modèle configuré installé, Kafka actif.
Aucun téléchargement automatique. Les appels ne sont jamais simulés ici.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import urllib.request
from uuid import uuid4

import llm
from rejeu import charger, verifier

ROOT = Path(__file__).resolve().parents[1]


def api(route, body=None, timeout=10):
    data = json.dumps(body).encode('utf-8') if body is not None else None
    req = urllib.request.Request(llm.URL.rstrip('/') + route, data=data,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as rep:
        return json.load(rep)


def evaluer(events):
    """Mesure les appels réels et sépare les décisions LLM des décisions de secours."""
    appels = [e['payload'] for e in events if e['event_type'] == 'appel_llm']
    decisions = [e['payload'] for e in events if e['event_type'] == 'decision'
                 and e['payload']['habitant'] == 'Ilse']
    rag = [e['payload'] for e in events if e['event_type'] == 'rag'
           and e['payload']['habitant'] == 'Ilse']
    valides = sum(a['resultat'].get('ok') is True for a in appels)
    latences = [a['resultat']['ms'] for a in appels]
    return dict(appels=len(appels), valides=valides,
                taux_exploitable=valides / len(appels) if appels else None,
                decisions_llm=sum(d.get('regle') == 'LLM' for d in decisions),
                replis=sum(d.get('regle', '').startswith('REPLI_') for d in decisions),
                decisions_total=len(decisions),
                decisions_avec_documents=sum(bool(r['documents']) for r in rag),
                latence_ms_moyenne=statistics.mean(latences) if latences else None,
                latence_ms_max=max(latences) if latences else None,
                tokens_entree=sum(a['resultat'].get('tokens_entree', 0) for a in appels),
                tokens_sortie=sum(a['resultat'].get('tokens_sortie', 0) for a in appels))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default='config/validation_llm.json')
    p.add_argument('--garder-charge', action='store_true')
    a = p.parse_args(argv)
    rid = 'validation-llm-' + uuid4().hex
    rapport = dict(success=False, run_id=rid, modele=llm.MODELE, url=llm.URL,
                   date=datetime.now(timezone.utc).isoformat(), cout_api_eur=0,
                   consommation_energetique='non mesurée')
    dossier = ROOT / 'data/runs' / rid
    dossier.mkdir(parents=True)
    debut = time.monotonic()
    charge = False
    try:
        tags = api('/api/tags')['models']
        modele = next((m for m in tags if m['name'] == llm.MODELE), None)
        if modele is None:
            raise RuntimeError(f'Modèle absent : {llm.MODELE}')
        rapport['serveur'] = api('/api/version')
        rapport['modele_installe'] = modele
        print('Préparation du modèle : premier appel JSON réel…', flush=True)
        charge = True
        rep = llm.decider('Tu es Ilse, parent de Corvale. Réponds en JSON.',
                         'Tu as de la fièvre et décides de rester à la Maison. '
                         'Donne choix=Maison et une raison courte en français.', ['Maison'], timeout=180)
        rapport['premier_appel'] = rep
        if not rep['ok']:
            raise RuntimeError('Premier appel inexploitable : ' + rep['erreur'])
        config_path = Path(a.config).resolve()
        config = json.loads(config_path.read_text(encoding='utf-8'))
        if config.get('strategie') != 'hybride' or config.get('mode', 'synchrone') != 'synchrone' or not config.get('rag'):
            raise ValueError('La validation nécessite hybride, synchrone et RAG activé')
        print(f"Premier JSON valide en {rep['ms']} ms. Run hybride via Kafka…", flush=True)
        commande = [sys.executable, '-B', 'backend/producteur_monde.py', '--config',
                    str(config_path), '--run-id', rid]
        rapport['commande'] = commande
        with (dossier / 'producteur.log').open('w', encoding='utf-8') as log:
            proc = subprocess.run(commande, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                  env=dict(os.environ, PYTHONIOENCODING='utf-8'),
                                  timeout=config['tours'] * (config['llm_timeout'] + 15) + 30)
        rapport['code_producteur'] = proc.returncode
        if proc.returncode:
            raise RuntimeError('Échec du producteur : voir ' + str(dossier / 'producteur.log'))
        events = charger(ROOT / 'data/corvale.sqlite', rid)
        rapport['rejeu'] = verifier(events, rid)
        bilan = evaluer(events)
        rapport['bilan'] = bilan
        # Un repli ne peut jamais valider la remise en service du modèle.
        if bilan['valides'] != config['tours'] or bilan['replis'] or bilan['decisions_llm'] != config['tours']:
            raise AssertionError('Toutes les décisions attendues ne proviennent pas du LLM')
        if not bilan['decisions_avec_documents']:
            raise AssertionError('Aucune décision exposée aux documents RAG')
        rapport['success'] = True
    except (Exception, KeyboardInterrupt) as exc:
        rapport['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        if charge and not a.garder_charge:
            try:
                rapport['dechargement'] = api('/api/generate', {'model': llm.MODELE, 'keep_alive': 0, 'stream': False}, timeout=15)
            except Exception as exc:
                rapport['erreur_dechargement'] = str(exc)
        rapport['duree_secondes'] = time.monotonic() - debut
        (dossier / 'validation_llm.json').write_text(json.dumps(rapport, indent=2, ensure_ascii=False), encoding='utf-8')
        (ROOT / 'data/validation_llm.json').write_text(json.dumps(rapport, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({k: rapport[k] for k in ('success', 'run_id', 'modele', 'bilan', 'error') if k in rapport}, ensure_ascii=False), flush=True)
    return 0 if rapport['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
