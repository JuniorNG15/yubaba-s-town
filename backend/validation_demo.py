"""Preuve réelle Kafka + Godot.

Commande (identifiant obligatoire) :
python backend/validation_demo.py --run-id demo-001
Prérequis : Kafka localhost:9092, godot dans PATH, producteur CLI disponible.
Le topic unique à une partition est conservé ; rapport data/validation_demo.json.
Godot doit lire --validation --run-id=ID et écrire VALIDATION_OK seulement
après vérification de l'état final reçu via le pont localhost:8765.
"""
import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

RACINE = Path(__file__).resolve().parents[1]
DELAI = 45.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--config', default='config/demo.json')
    parser.add_argument('--replay', action='store_true', help='Republier le run SQLite sans moteur ni LLM')
    args = parser.parse_args()
    debut = time.monotonic()
    # Trois secondes réservées à l'arrêt des enfants et à la capture des sorties.
    limite = debut + DELAI - 3.0
    topic = 'validation-demo-' + uuid4().hex
    rapport = {
        'success': False, 'run_id': args.run_id, 'topic': topic,
        'bootstrap': 'localhost:9092', 'partition_count': 1,
        'topic_created': False,
        'started_at': datetime.now(timezone.utc).isoformat(),
        'processes': {}, 'error': None,
    }
    enfants = []
    rapport_ecrit = False

    def restant():
        duree = limite - time.monotonic()
        if duree <= 0:
            raise TimeoutError('Délai de validation dépassé (budget total 45 secondes)')
        return duree

    def lancer(nom, commande):
        restant()
        info = {'command': commande, 'stdout': '', 'stderr': '', 'returncode': None}
        rapport['processes'][nom] = info
        proc = subprocess.Popen(commande, cwd=RACINE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        tampons = {'stdout': bytearray(), 'stderr': bytearray()}
        lecteurs = []
        enfants.append((proc, info, tampons, lecteurs))

        def lire(tube, tampon):
            try:
                while True:
                    morceau = tube.read1(4096)
                    if not morceau:
                        break
                    tampon.extend(morceau)
            except OSError as exc:
                info['capture_error'] = str(exc)
            finally:
                tube.close()

        for cle in tampons:
            lecteur = threading.Thread(target=lire, args=(getattr(proc, cle), tampons[cle]),
                                       daemon=True)
            lecteur.start()
            lecteurs.append(lecteur)
        return proc, tampons

    try:
        if not args.run_id.strip():
            raise ValueError('--run-id doit être non vide')
        godot = shutil.which('godot') or shutil.which('godot4')
        if godot is None:
            raise RuntimeError('Exécutable godot/godot4 introuvable dans PATH')
        from confluent_kafka.admin import AdminClient, NewTopic

        admin = AdminClient({'bootstrap.servers': 'localhost:9092'})
        futurs = admin.create_topics(
            [NewTopic(topic, num_partitions=1, replication_factor=1)],
            operation_timeout=min(8, restant()), request_timeout=min(10, restant()))
        futurs[topic].result(timeout=min(10, restant()))
        rapport['topic_created'] = True
        pont, sorties_pont = lancer('pont', [
            sys.executable, '-u', 'backend/pont.py', '--topic', topic,
            '--run-id', args.run_id, '--port', '8765', '--bootstrap', 'localhost:9092'])
        while b'PONT_PRET ' not in sorties_pont['stdout']:
            if pont.poll() is not None:
                raise RuntimeError("Le pont s'est arrêté avant d'être prêt")
            time.sleep(min(0.05, restant()))
        godot_proc, sorties_godot = lancer('godot', [
            godot, '--headless', '--path', str(RACINE), '--log-file', str(RACINE / '.godot/validation.log'), '--',
            '--validation', '--run-id=' + args.run_id])
        publication = [
            sys.executable, '-u', 'backend/producteur_monde.py',
            '--config', args.config, '--topic', topic,
            '--run-id', args.run_id, '--pause', '0']
        if args.replay:
            publication = [sys.executable, '-u', 'backend/rejeu.py', '--topic', topic, '--run-id', args.run_id]
        producteur, _ = lancer('producteur', publication)
        while producteur.poll() is None or godot_proc.poll() is None:
            if pont.poll() is not None:
                raise RuntimeError("Le pont s'est arrêté pendant la validation")
            if producteur.poll() not in (None, 0):
                raise RuntimeError(f'Échec producteur : code {producteur.returncode}')
            if godot_proc.poll() not in (None, 0):
                raise RuntimeError(f'Échec Godot : code {godot_proc.returncode}')
            time.sleep(min(0.05, restant()))
        for proc, _, _, lecteurs in enfants:
            if proc is godot_proc:
                for lecteur in lecteurs:
                    lecteur.join(timeout=restant())
                    if lecteur.is_alive():
                        raise TimeoutError('Capture de sortie Godot inachevée')
        preuve = bytes(sorties_godot['stdout']).decode('utf-8', errors='replace')
        if producteur.returncode != 0 or godot_proc.returncode != 0:
            raise RuntimeError('Code retour non nul')
        if pont.poll() is not None:
            raise RuntimeError('Le pont a quitté avant la preuve finale')
        if re.search(r'(?m)^VALIDATION_OK(?:\s|$)', preuve) is None:
            raise RuntimeError('Preuve VALIDATION_OK absente de stdout Godot')
        rapport['success'] = True
    except (Exception, KeyboardInterrupt) as exc:
        rapport['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        # Exclusivement les processus lancés ici, jamais de kill global.
        for proc, info, tampons, lecteurs in reversed(enfants):
            try:
                if proc.poll() is None:
                    info['terminated_by_orchestrator'] = True
                    proc.terminate()
                    try:
                        proc.wait(timeout=0.2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=0.2)
                for lecteur in lecteurs:
                    lecteur.join(timeout=0.2)
                if any(lecteur.is_alive() for lecteur in lecteurs) or info.get('capture_error'):
                    raise RuntimeError('Capture des sorties inachevée')
            except Exception as exc:
                rapport['success'] = False
                rapport['error'] = (rapport['error'] or '') + f' ; nettoyage : {exc}'
            info['returncode'] = proc.poll()
            for cle, tampon in tampons.items():
                brut = bytes(tampon)
                # Texte sans normalisation de lignes ; base64 préserve les octets exacts.
                info[cle] = brut.decode('utf-8', errors='surrogateescape')
                info[cle + '_base64'] = base64.b64encode(brut).decode('ascii')
        rapport['duration_seconds'] = time.monotonic() - debut
        destination = RACINE / 'data' / 'validation_demo.json'
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(rapport, indent=2, ensure_ascii=True) + '\n',
                                   encoding='utf-8')
            rapport_ecrit = True
        except OSError as exc:
            print(f'Impossible de sauvegarder le rapport : {exc}', file=sys.stderr)
    if not rapport_ecrit:
        return 1
    print(f"{'VALIDATION_OK' if rapport['success'] else 'VALIDATION_ECHEC'} : {destination}")
    if rapport['error']:
        print(rapport['error'], file=sys.stderr)
    return 0 if rapport['success'] else 1


if __name__ == '__main__':
    sys.exit(main())
