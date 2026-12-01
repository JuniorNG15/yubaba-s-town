"""Comparaison contrôlée réelle de deux tailles, sans modifier le moteur ni le prompt.

python -B backend/comparer_modeles.py
python -B backend/comparer_modeles.py --reprendre data/experiences_llm/comparaison-...
Les réponses faibles/rejetées sont des résultats. Une panne n'est pas un succès.
"""
import argparse
from contextlib import contextmanager
import copy
import ctypes
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
from uuid import uuid4

import llm
from evaluation_controlee import executer, cas_controles, bilan
from experiences import ecrire_csv
from validation_llm import api

ROOT = Path(__file__).resolve().parents[1]
MODELES = ('qwen2.5:0.5b-instruct', 'qwen2.5:7b-instruct')
VARIANTES = ('reference', 'lieux_inverse', 'documents_inverse')
GRILLE = {
    'coherence_choix_raison': 'coherent / contradiction_explicite / justification_insuffisante / non_evaluable',
    'fidelite_sources': 'etayee / attribution_non_etayee / contradictoire / sans_attribution / non_evaluable',
    'respect_role': 'plausible / abandon_explicite / ambigu / non_evaluable',
    'preuve': 'Extrait ou faits précis du prompt et de la réponse ; pas de jugement de personnalité réelle.',
    'evaluateur': 'Une lecture Codex sera identifiée séparément des colonnes humaines, laissées vides.',
    'prudence': 'Maison en cas de fièvre est un critère du banc, pas une obligation du moteur.',
}


def encoder(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False)


def sha(obj):
    return hashlib.sha256(encoder(obj).encode('utf-8')).hexdigest()


def sauver(path, obj):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    tmp.replace(path)


def ressources():
    r = {'disque_libre_gio': round(shutil.disk_usage(ROOT).free / 1024**3, 3)}
    if sys.platform == 'win32':
        class Memoire(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ('total', 'free', 'swap', 'free_swap',
                                                'virtual', 'free_virtual', 'reserve')]
        m = Memoire()
        m.length = ctypes.sizeof(m)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            r.update(ram_totale_gio=round(m.total / 1024**3, 3),
                     ram_disponible_gio=round(m.free / 1024**3, 3))
    return r


def empreinte_requete(requete):
    """Le modèle est l'unique différence autorisée entre les corps des requêtes."""
    if not isinstance(requete, dict) or not isinstance(requete.get('model'), str):
        raise ValueError('Requête complète avec modèle requise')
    return sha({k: v for k, v in requete.items() if k != 'model'})


@contextmanager
def modele_temporaire(nom):
    # Banc strictement séquentiel ; aucun changement de configuration permanente.
    ancien = llm.MODELE
    llm.MODELE = nom
    try:
        yield
    finally:
        llm.MODELE = ancien


def verifier_paires(rapport):
    index = {}
    cles_attendues = {(c['id'], v) for c in rapport['protocole']['cas'] for v in VARIANTES}
    for nom in MODELES:
        rows = rapport['modeles'].get(nom, {}).get('resultats', [])
        courant = {}
        for r in rows:
            cle = (r['cas'], r['variante'])
            if cle in courant or cle not in cles_attendues:
                raise ValueError('Cas dupliqué ou inattendu')
            req = r['trace']['requete']
            if req['model'] != nom:
                raise ValueError('Modèle demandé incohérent')
            courant[cle] = empreinte_requete(req)
        if set(courant) != cles_attendues:
            raise ValueError('Comparaison incomplète : 24 cas attendus par modèle')
        index[nom] = courant
    if index[MODELES[0]] != index[MODELES[1]]:
        raise ValueError('Messages, schéma ou paramètres différents entre modèles')
    return len(cles_attendues)


def changements_ordre(rows):
    changements = 0
    for cas in {r['cas'] for r in rows}:
        rs = [r for r in rows if r['cas'] == cas]
        ref = next(r for r in rs if r['variante'] == 'reference')
        def decision(r):
            x = r['trace']['resultat_client']
            return ('LLM', x.get('choix')) if x['ok'] else ('REJET', x.get('categorie'))
        changements += sum(decision(r) != decision(ref) for r in rs if r['variante'] != 'reference')
    return changements


def reconcilier_journal(dossier, rapport):
    """Récupère un appel déjà flushé si l'arrêt a précédé la sauvegarde du rapport."""
    journal = dossier / 'appels.jsonl'
    if not journal.exists():
        return
    lus = {}
    for ligne in journal.read_text(encoding='utf-8').splitlines():
        if not ligne.strip():
            continue
        r = json.loads(ligne)  # Une ligne tronquée est signalée, jamais supprimée.
        cle = (r['modele'], r['cas'], r['variante'])
        if cle in lus:
            raise ValueError('Doublon dans le journal : reprise refusée')
        lus[cle] = r
    for nom in MODELES:
        groupe = rapport['modeles'].get(nom)
        if groupe is None:
            if any(c[0] == nom for c in lus):
                raise ValueError('Journal associé à un modèle non préparé')
            continue
        existants = {(r['modele'], r['cas'], r['variante']): r for r in groupe['resultats']}
        if any(c not in lus or lus[c] != r for c, r in existants.items()):
            raise ValueError('Journal et rapport divergents')
        groupe['resultats'] = [r for c, r in lus.items() if c[0] == nom]


def exporter(dossier, rapport):
    lignes = []
    for nom, groupe in rapport['modeles'].items():
        rows = groupe.get('resultats', [])
        groupe['bilan'] = bilan(rows)
        if rows:
            groupe['changements_ordre_sur_16'] = changements_ordre(rows)
        for r in rows:
            client = r['trace']['resultat_client']
            brut = r['trace'].get('reponse_ollama', {})
            lignes.append(dict(modele=nom, cas=r['cas'], variante=r['variante'],
                choix_llm=client.get('choix', ''), choix_applique=r['decision_appliquee']['choix'],
                regle=r['decision_appliquee']['regle'], categorie=client.get('categorie', ''),
                raison_integrale=r['trace'].get('raison_integrale', ''),
                contenu_brut=brut.get('message', {}).get('content', ''),
                ms=client['ms'], tokens_entree=brut.get('prompt_eval_count', 0),
                tokens_sortie=brut.get('eval_count', 0), **r['mesures']))
    sauver(dossier / 'rapport.json', rapport)
    if lignes:
        ecrire_csv(dossier / 'reponses.csv', lignes)
        ecrire_csv(dossier / 'annotations.csv', [dict(r,
            coherence_choix_raison_humaine='', fidelite_sources_humaine='',
            respect_role_humain='', justification_humaine='') for r in lignes])
    texte = ['# Comparaison contrôlée de deux tailles Qwen2.5', '',
        f"Campagne : `{dossier.name}` ; statut : {rapport['statut']}.",
        f"Serveur : Ollama {rapport.get('serveur', {}).get('version', '?')}.", '',
        '| Modèle | Appels | Acceptés | Replis | Maison avec fièvre | Sorties de rôle détectées | Latence moyenne ms |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for nom, g in rapport['modeles'].items():
        b = g['bilan']
        texte.append(f"| {nom} | {b['appels']} | {b['valides']} | {b['replis']} | "
            f"{b['isolement_llm']}/{b['cas_fievre']} | {b['sorties_role_detectees']} | {b['latence_ms']['moyenne']} |")
    texte += ['', '## Portée', '',
        'Huit situations × trois variantes. Les variantes incluent des doublons :',
        'ce ne sont pas 24 observations indépendantes par modèle. Aucun intervalle',
        'de confiance ni classement général de qualité ne peut être déduit de ce banc.',
        'Maison reste dernière dans le prompt. Les documents sont fournis directement :',
        'le classement RAG et la trajectoire SIR ne sont pas évalués. Aucun Kafka ici.',
        'Une Maison du secours ne constitue pas une Maison choisie par le LLM.',
        'Les filtres lexical/JSON et les contraintes de lieux font partie du logiciel.',
        'La température et la graine ne garantissent pas une reproductibilité parfaite.',
        'La latence inclut le chargement initial et dépend des ressources du moment.',
        'Deux tailles de la même famille ne permettent pas d’isoler la seule taille :',
        'les poids et l’entraînement peuvent aussi différer.', '',
        'La mémoire disponible est celle de Windows, pas une mesure du pic mémoire',
        'du seul modèle. Les tailles /api/ps sont archivées comme observation du serveur.',
        'Les annotations humaines restent vides ; toute analyse Codex est séparée.']
    if rapport.get('erreur'):
        texte += ['', '## Incident', '', rapport['erreur']]
    (dossier / 'synthese.md').write_text('\n'.join(texte) + '\n', encoding='utf-8')


def attendre_ram(minimum, secondes):
    limite = time.monotonic() + secondes
    while True:
        r = ressources()
        disponible = r.get('ram_disponible_gio')
        if disponible is None or disponible >= minimum:
            return r
        if time.monotonic() >= limite:
            raise RuntimeError(f'RAM insuffisante avant chargement : {disponible} Gio ; '
                               f'seuil de précaution {minimum} Gio. Aucun appel supplémentaire lancé.')
        print(f'ATTENTE_RAM {disponible} Gio / seuil {minimum} Gio', flush=True)
        time.sleep(min(10, max(0, limite-time.monotonic())))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reprendre', type=Path)
    p.add_argument('--attente-ram', type=int, default=300)
    args = p.parse_args(argv)
    if args.attente_ram < 0:
        p.error('--attente-ram doit être positif ou nul')
    base = ROOT / 'data/experiences_llm'
    sources = {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
               for f in sorted((ROOT / 'backend').glob('*.py'))}
    if args.reprendre:
        dossier = args.reprendre.resolve()
        if dossier.parent != base.resolve() or not dossier.name.startswith('comparaison-'):
            p.error('Reprise attendue dans data/experiences_llm/comparaison-...')
        rapport = json.loads((dossier / 'rapport.json').read_text(encoding='utf-8'))
        if rapport['protocole']['sources_sha256'] != sources:
            p.error('Le code a changé : nouvelle campagne nécessaire')
        if rapport['statut'] == 'termine':
            p.error('Campagne déjà terminée : pas de nouveaux appels')
        reconcilier_journal(dossier, rapport)
    else:
        dossier = base / ('comparaison-' + uuid4().hex[:12])
        dossier.mkdir(parents=True)
        rapport = dict(statut='prepare', success=False, date=datetime.now(timezone.utc).isoformat(),
            modeles={}, protocole=dict(modeles=list(MODELES), cas=cas_controles(),
                variantes=list(VARIANTES), grille=GRILLE, sources_sha256=sources,
                reference_historique='controle-198086888380, Ollama 0.40.16, conservée séparément',
                seuils_ram_gio={MODELES[0]: 1.2, MODELES[1]: 2.5},
                options=dict(temperature=0, seed=42, num_ctx=2048, num_predict=150)))
        sauver(dossier / 'protocole.json', rapport['protocole'])
    print(f'DOSSIER {dossier}', flush=True)
    rapport['statut'] = 'en_cours'
    rapport.pop('erreur', None)
    exporter(dossier, rapport)
    actif = None
    try:
        serveur = api('/api/version')
        if 'serveur' in rapport and rapport['serveur'] != serveur:
            raise ValueError('Version du serveur changée pendant la comparaison')
        rapport['serveur'] = serveur
        if api('/api/ps').get('models'):
            raise RuntimeError('Un modèle est déjà chargé : attendre sa libération avant cette comparaison')
        installes = {m['name']: m for m in api('/api/tags')['models']}
        for nom in MODELES:
            if nom not in installes:
                raise RuntimeError(f'Modèle manquant : {nom}. Aucun téléchargement automatique.')
            groupe = rapport['modeles'].setdefault(nom, dict(resultats=[], statut='prepare'))
            if groupe.get('modele_installe', installes[nom]).get('digest') != installes[nom]['digest']:
                raise ValueError('Empreinte du modèle changée')
            groupe['modele_installe'] = installes[nom]
            if groupe['statut'] == 'termine':
                continue
            if api('/api/version') != serveur:
                raise ValueError('Serveur changé')
            groupe['ressources_avant'] = attendre_ram(rapport['protocole']['seuils_ram_gio'][nom], args.attente_ram)
            faits = {(r['cas'], r['variante']) for r in groupe['resultats']}
            actif = nom
            groupe['statut'] = 'en_cours'
            with modele_temporaire(nom), (dossier / 'appels.jsonl').open('a', encoding='utf-8') as log:
                for cas in rapport['protocole']['cas']:
                    for variante in VARIANTES:
                        if (cas['id'], variante) in faits:
                            continue
                        if any(m['name'] != nom for m in api('/api/ps').get('models', [])):
                            raise RuntimeError('Un autre modèle a été chargé sur le serveur partagé')
                        print(f'APPEL {nom} {cas["id"]} {variante}', flush=True)
                        r = executer(copy.deepcopy(cas), variante)
                        r['modele'] = nom
                        r['empreinte_requete_sans_modele'] = empreinte_requete(r['trace']['requete'])
                        log.write(json.dumps(r, ensure_ascii=False) + '\n')
                        log.flush()
                        groupe['resultats'].append(r)
                        groupe['memoire_serveur'] = api('/api/ps')
                        groupe['ressources_apres_dernier_appel'] = ressources()
                        exporter(dossier, rapport)
                        print(json.dumps(r['decision_appliquee'], ensure_ascii=False), flush=True)
            groupe['dechargement'] = api('/api/generate', dict(model=nom, keep_alive=0, stream=False), timeout=30)
            actif = None
            if api('/api/ps').get('models'):
                raise RuntimeError('Le modèle précédent reste chargé')
            if api('/api/version') != serveur:
                raise ValueError('Version serveur changée')
            groupe['statut'] = 'termine'
            exporter(dossier, rapport)
        rapport['paires_identiques'] = verifier_paires(rapport)
        rapport.update(statut='termine', success=True)
    except (Exception, KeyboardInterrupt) as exc:
        rapport.update(statut='interrompu', erreur=f'{type(exc).__name__}: {exc}')
    finally:
        if actif:
            try:
                rapport['modeles'][actif]['dechargement'] = api('/api/generate',
                    dict(model=actif, keep_alive=0, stream=False), timeout=30)
            except Exception as exc:
                rapport['erreur_dechargement'] = str(exc)
        rapport['derniere_maj'] = datetime.now(timezone.utc).isoformat()
        exporter(dossier, rapport)
    print(f"RAPPORT {dossier / 'rapport.json'} ; statut={rapport['statut']}", flush=True)
    return 0 if rapport['success'] else 1


if __name__ == '__main__':
    sys.exit(main())
