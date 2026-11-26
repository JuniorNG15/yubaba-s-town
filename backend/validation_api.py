"""Validation réelle de l'API, des interventions et de l'arrêt coopératif.

Lancer depuis la racine, Kafka actif et port 8780 libre.
Le script ne termine que les processus qu'il a créés.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import threading
from http.server import ThreadingHTTPServer
import urllib.request

from rejeu import charger, verifier
from serveur import Controller, Handler

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8780/api/'


def requete(route, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + route, data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=8) as rep:
        return json.load(rep)


def main():
    rapport = dict(success=False)
    enfants = []
    fichiers = []
    serveur = None
    controleur = None
    try:
        # Ne jamais prendre le contrôle d'un serveur déjà lancé par l'utilisateur.
        try:
            requete('state')
        except OSError:
            pass
        else:
            raise RuntimeError('Le port 8780 contient déjà une API : fermer cette API avant ce test')
        destination = ROOT / 'data'
        destination.mkdir(exist_ok=True)
        controleur = Controller(ROOT)
        serveur = ThreadingHTTPServer(('127.0.0.1', 8780), Handler)
        serveur.controller = controleur
        serveur.daemon_threads = True
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        depart = requete('start', dict(tours=40, pause=.12, rag=True, mode='asynchrone',
                                      secondes_par_tour=.1, nombre_agents=8))
        rid = depart['run_id']
        rapport['run_id'] = rid
        godot = shutil.which('godot') or shutil.which('godot4')
        if not godot:
            raise RuntimeError('Godot absent')
        rendu = (destination / 'validation_api_godot.log').open('w', encoding='utf-8')
        fichiers.append(rendu)
        visualisation = subprocess.Popen([godot, '--headless', '--path', str(ROOT),
            '--log-file', str(ROOT / '.godot/validation-api.log'), '--', '--validation', '--run-id=' + rid],
            cwd=ROOT, stdout=rendu, stderr=rendu)
        enfants.append(visualisation)
        intervention = requete('inject', dict(source='Dispensaire', contenu="L'eau du puits est saine.",
                                             cible='puits', valeur=0))
        rapport['injection_id'] = intervention['injection_id']
        limite = time.monotonic() + 32
        while True:
            etat = requete('state')
            if etat.get('progress', {}).get('tour', 0) >= 5:
                break
            if not etat['active']:
                raise RuntimeError('Run interrompu avant le cinquième tour')
            if time.monotonic() > limite:
                raise TimeoutError('Progression insuffisante')
            time.sleep(.1)
        requete('stop', {})
        while requete('state')['active']:
            if time.monotonic() > limite:
                raise TimeoutError('Arrêt coopératif non confirmé')
            time.sleep(.1)
        events = charger(ROOT / 'data/corvale.sqlite', rid)
        rapport['rejeu'] = verifier(events, rid)
        if not any(e['event_type'] == 'injection' for e in events):
            raise AssertionError('Intervention non appliquée')
        if not 5 <= events[-1]['sim_time'] < 40:
            raise AssertionError("L'arrêt n'a pas interrompu le run")
        if visualisation.wait(timeout=8) != 0:
            raise RuntimeError('Validation Godot échouée : voir validation_api_godot.log')
        rendu.flush()
        if 'VALIDATION_OK' not in (destination / 'validation_api_godot.log').read_text(encoding='utf-8', errors='replace'):
            raise AssertionError('Preuve Godot absente')
        rapport['success'] = True
    except (Exception, KeyboardInterrupt) as exc:
        rapport['error'] = str(exc)
    finally:
        if serveur:
            serveur.shutdown()
            serveur.server_close()
        if controleur:
            controleur.close()
        for proc in reversed(enfants):
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
        for fichier in fichiers:
            fichier.close()
        (ROOT / 'data/validation_api.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in rapport.items() if k != 'rejeu'}, ensure_ascii=False))
    return 0 if rapport['success'] else 1


if __name__ == '__main__':
    sys.exit(main())
