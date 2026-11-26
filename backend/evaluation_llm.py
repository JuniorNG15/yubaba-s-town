"""Campagne réelle règles/hybride ± RAG, cinq graines, journaux Kafka/SQLite.

python backend/evaluation_llm.py
Chaque invocation crée un dossier neuf ; aucun résultat précédent n'est écrasé.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

from experiences import statistiques, ecrire_csv
from rejeu import charger, verifier
from validation_llm import api, evaluer
import llm

ROOT = Path(__file__).resolve().parents[1]


def analyser(events, config):
    replay = verifier(events, events[0]['run_id'])
    courbe = [e['payload'] for e in events if e['event_type'] == 'indicateurs']
    if [p['tour'] for p in courbe] != list(range(config['tours'] + 1)):
        raise ValueError('Trajectoire incomplète')
    bilan = evaluer(events)
    appels = [e for e in events if e['event_type'] == 'appel_llm']
    erreurs = Counter(e['payload']['resultat'].get('categorie', 'inconnue')
                      for e in appels if not e['payload']['resultat']['ok'])
    choix = Counter(e['payload']['resultat']['choix'] for e in appels
                    if e['payload']['resultat']['ok'])
    return dict(run_id=events[0]['run_id'], config=config, rejeu=replay,
                bilan=bilan, erreurs=dict(erreurs), choix=dict(choix),
                latences_ms=[e['payload']['resultat']['ms'] for e in appels],
                pic_infectes=max(p['I'] for p in courbe),
                infectes_cumules=config['nombre_agents'] - courbe[-1]['S'],
                exactitude_finale=courbe[-1]['exactitude'],
                accord_final=courbe[-1]['accord'],
                courbe=[{k: p[k] for k in ('tour', 'S', 'I', 'R', 'exactitude', 'accord')}
                        for p in courbe])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graines', type=int, default=5)
    parser.add_argument('--tours', type=int, default=20)
    args = parser.parse_args(argv)
    if args.graines < 5 or args.tours < 20:
        parser.error('Au moins cinq graines et vingt tours requis')
    identifiant = 'evaluation-' + uuid4().hex[:12]
    dossier = ROOT / 'data/experiences_llm' / identifiant
    dossier.mkdir(parents=True)
    rapport = dict(success=False, date=datetime.now(timezone.utc).isoformat(),
        modele=llm.MODELE, runs=[], groupes={},
        protocole=dict(graines=list(range(args.graines)), tours=args.tours,
            agents_llm=['Ilse'], mode='synchrone', intervention_externe=None,
            transport='Kafka, une partition ; journal JSONL et SQLite',
            options_llm=dict(temperature=0, seed=42, num_ctx=2048, num_predict=150),
            sources_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in sorted((ROOT / 'backend').glob('*.py'))},
            corpus_sha256=hashlib.sha256((ROOT / 'data/corpus.jsonl').read_bytes()).hexdigest()),
        limites=['Simulation fictive, sept habitants, un seul agent LLM.',
                 'Même graine ne garantit pas les mêmes contacts après divergence.',
                 'La validité du JSON ne mesure pas la qualité du raisonnement.',
                 'La pertinence RAG et la fidélité au rôle nécessitent une annotation humaine.',
                 'Campagne limitée à vingt tours, sans comparaison de dates de démenti.'])
    def sauvegarder():
        (dossier / 'rapport.json').write_text(json.dumps(rapport, ensure_ascii=False,
            indent=2, allow_nan=False), encoding='utf-8')
    debut = time.monotonic()
    charge = False
    annotations = []
    try:
        rapport['serveur'] = api('/api/version')
        rapport['modele_installe'] = next(m for m in api('/api/tags')['models']
                                        if m['name'] == llm.MODELE)
        subprocess.run([sys.executable, '-B', 'backend/preparer_kafka.py'], cwd=ROOT,
                       check=True, timeout=45)
        charge = True
        for strategie in ('regles', 'hybride'):
            for rag in (False, True):
                for graine in range(args.graines):
                    rid = f'{identifiant}-{strategie}-rag{int(rag)}-g{graine}'
                    config = dict(strategie=strategie, agents_llm=['Ilse'], rag=rag,
                        mode='synchrone', nombre_agents=7, graine=graine,
                        tours=args.tours, pause=0, beta=.25, gamma=.1,
                        delai_bulletin=2, politique='marche2', llm_timeout=120,
                        llm_reessai_tours=5, delai_decision=125)
                    chemin = dossier / (rid + '.json')
                    chemin.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
                    print(f'DEBUT {rid}', flush=True)
                    with (dossier / (rid + '.log')).open('w', encoding='utf-8') as log:
                        subprocess.run([sys.executable, '-B', 'backend/producteur_monde.py',
                            '--config', str(chemin), '--run-id', rid], cwd=ROOT,
                            env=dict(os.environ, PYTHONIOENCODING='utf-8'),
                            stdout=log, stderr=subprocess.STDOUT, check=True,
                            timeout=args.tours * 135 + 45)
                    events = charger(ROOT / 'data/corvale.sqlite', rid)
                    resultat = analyser(events, config)
                    rapport['runs'].append(resultat)
                    for e in events:
                        if e['event_type'] != 'appel_llm':
                            continue
                        p = e['payload']
                        annotations.append(dict(run_id=rid, tour=e['sim_time'],
                            habitant=p['habitant'], rag=rag,
                            documents=json.dumps(p['documents'], ensure_ascii=False),
                            resultat=json.dumps(p['resultat'], ensure_ascii=False),
                            fidelite_role='', pertinence_documents='', justification_annotation=''))
                    sauvegarder()
                    print(f"FIN {rid} : {resultat['bilan']}", flush=True)
        for strategie in ('regles', 'hybride'):
            for rag in (False, True):
                runs = [r for r in rapport['runs'] if r['config']['strategie'] == strategie
                        and r['config']['rag'] == rag]
                rapport['groupes'][f'{strategie}_rag{int(rag)}'] = dict(
                    n=len(runs), appels=sum(r['bilan']['appels'] for r in runs),
                    valides=sum(r['bilan']['valides'] for r in runs),
                    replis=sum(r['bilan']['replis'] for r in runs),
                    latence_ms=statistiques([v for r in runs for v in r['latences_ms']]),
                    infectes_cumules=statistiques([r['infectes_cumules'] for r in runs]),
                    exactitude_finale=statistiques([r['exactitude_finale'] for r in runs]))
        ecrire_csv(dossier / 'annotations.csv', annotations)
        ecrire_csv(dossier / 'individus.csv', [dict(run_id=r['run_id'],
            strategie=r['config']['strategie'], rag=r['config']['rag'],
            graine=r['config']['graine'], infectes_cumules=r['infectes_cumules'],
            exactitude_finale=r['exactitude_finale'], **r['bilan']) for r in rapport['runs']])
        rapport['success'] = all(r['bilan']['valides'] > 0 for r in rapport['runs']
                                if r['config']['strategie'] == 'hybride')
        rapport['sans_repli'] = all(r['bilan']['replis'] == 0 for r in rapport['runs'])
    except (Exception, KeyboardInterrupt) as exc:
        rapport['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        if charge:
            try:
                rapport['dechargement'] = api('/api/generate',
                    dict(model=llm.MODELE, keep_alive=0, stream=False), timeout=30)
            except Exception as exc:
                rapport['erreur_dechargement'] = str(exc)
        rapport['duree_secondes'] = time.monotonic() - debut
        sauvegarder()
    print(f"RAPPORT {dossier / 'rapport.json'} ; success={rapport['success']}", flush=True)
    return 0 if rapport['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
