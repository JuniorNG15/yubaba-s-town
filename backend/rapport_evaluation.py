"""Exporte la synthèse et un échantillon systématique d'une campagne terminée."""
import argparse
from collections import Counter
import json
from pathlib import Path

from experiences import graphique, statistiques
from rejeu import charger

ROOT = Path(__file__).resolve().parents[1]


def exporter(dossier):
    dossier = Path(dossier)
    rapport = json.loads((dossier / 'rapport.json').read_text(encoding='utf-8'))
    lignes = ['# Évaluation du LLM actuel', '',
        f"Modèle : `{rapport['modele']}`. Campagne : `{dossier.name}`.", '',
        f"État : {'terminée' if rapport['success'] else 'partielle ou en échec'} ; "
        f"{len(rapport['runs'])}/{4 * len(rapport['protocole']['graines'])} runs archivés.", '',
        f"{len(rapport['protocole']['graines'])} graines par condition, "
        f"{rapport['protocole']['tours']} tours, sept habitants, Ilse seule en LLM.",
        'Paramètres identiques entre conditions ; aucune intervention externe.',
        'Les runs passent par Kafka et SQLite ; leur SIR est vérifié par rejeu.', '',
        '| Condition | Appels valides | Replis | Latence moyenne (ms) | Touchés : moyenne [min–max] |',
        '|---|---:|---:|---:|---:|']
    for nom, g in rapport['groupes'].items():
        s = g['infectes_cumules']
        lat = g['latence_ms']['moyenne']
        lignes.append(f"| {nom} | {g['valides']}/{g['appels']} | {g['replis']} | "
                      f"{round(lat, 1) if lat is not None else '—'} | "
                      f"{s['moyenne']:.1f} [{s['min']}–{s['max']}] |")
        runs = [r for r in rapport['runs'] if
                f"{r['config']['strategie']}_rag{int(r['config']['rag'])}" == nom]
        courbe = [dict(tour=t, **{k: statistiques([r['courbe'][t][k] for r in runs])
                    for k in 'SIR'}) for t in range(len(runs[0]['courbe']))]
        graphique(dict(courbe=courbe), nom, dossier / (nom + '.svg'))
    echantillon = []
    comportements = {}
    for r in rapport['runs']:
        events = charger(ROOT / 'data/corvale.sqlite', r['run_id'])
        groupe = f"{r['config']['strategie']}_rag{int(r['config']['rag'])}"
        compte = comportements.setdefault(groupe, Counter())
        etat, etats_decision = None, {}
        for e in events:
            p = e['payload']
            if p.get('habitant') == 'Ilse':
                if e['event_type'] == 'init':
                    etat = p['etat']
                elif e['event_type'] == 'contamination':
                    etat = 'I'
                elif e['event_type'] == 'guerison':
                    etat = 'R'
                elif e['event_type'] == 'decision':
                    etats_decision[e['sim_time']] = etat
                    compte['decisions'] += 1
                    compte['maison'] += p['choix'] == 'Maison'
                    compte['decisions_malade'] += etat == 'I'
                    compte['maison_malade'] += etat == 'I' and p['choix'] == 'Maison'
            if e['event_type'] == 'appel_llm' and e['sim_time'] in (1, 5, 10, 15, 20):
                docs = [d['payload']['documents'] for d in events
                        if d['event_type'] == 'rag' and d['sim_time'] == e['sim_time']
                        and d['payload']['habitant'] == 'Ilse']
                echantillon.append(dict(run_id=r['run_id'], tour=e['sim_time'],
                    etat_avant_decision=etats_decision[e['sim_time']],
                    resultat=e['payload']['resultat'], documents=docs[0] if docs else []))
    (dossier / 'echantillon.json').write_text(json.dumps(echantillon, ensure_ascii=False,
        indent=2), encoding='utf-8')
    (dossier / 'comportements.json').write_text(json.dumps(comportements,
        ensure_ascii=False, indent=2), encoding='utf-8')
    lignes += ['', '## Comportement observé d’Ilse', '',
        '| Condition | Maison / décisions | Maison pendant maladie / décisions malade |',
        '|---|---:|---:|']
    for nom, c in comportements.items():
        lignes.append(f"| {nom} | {c['maison']}/{c['decisions']} | "
                      f"{c['maison_malade']}/{c['decisions_malade']} |")
    lignes += ['', 'Un dénominateur nul pour la maladie signifie qu’Ilse n’a jamais décidé malade',
               'dans cette condition ; il ne permet pas d’évaluer son comportement avec symptômes.']
    lignes += ['', '## Interprétation', '',
        'Les taux de validité portent sur les réponses structurées acceptées par le moteur.',
        'Les différences sanitaires sont descriptives : cinq graines, sept habitants, un agent LLM.',
        'Une graine commune ne garantit pas des contacts identiques après divergence.',
        'La présence de documents dans le contexte ne prouve pas leur utilisation correcte.',
        'Le RAG modifie aussi directement les croyances dans le moteur, y compris en mode règles.',
        'Il est donc impossible d’attribuer tout effet RAG au raisonnement du LLM.', '',
        '## Examen qualitatif', '',
        'L’échantillon systématique contient les tours 1, 5, 10, 15 et 20 de chaque run hybride.',
        '`echantillon.json` conserve les réponses et les documents complets associés.',
        '`annotations.csv` contient toutes les décisions ; ses colonnes de jugement humain restent vides.',
        'Les raisons sont limitées à 140 caractères par le client actuel : leur analyse est partielle.', '',
        '## Limites', ''] + ['- ' + s for s in rapport['limites']]
    (dossier / 'synthese.md').write_text('\n'.join(lignes) + '\n', encoding='utf-8')
    return dossier / 'synthese.md'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dossier')
    print(exporter(parser.parse_args().dossier))
