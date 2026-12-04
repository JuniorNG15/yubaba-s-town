"""Vérifie l’API, Kafka et Godot dans un espace de données isolé."""
import argparse
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from llm import modeles
from rejeu import charger, verifier
from serveur import Controller, Handler


def ouvert(port):
    with socket.socket() as client:
        client.settimeout(.35)
        return client.connect_ex(("127.0.0.1", port)) == 0


def appeler(action, corps):
    demande = urllib.request.Request(f"http://127.0.0.1:8780/api/{action}",
                                     data=json.dumps(corps).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(demande, timeout=12) as reponse:
        return json.load(reponse)


def executer(godot, dossier, mode, modele):
    simulation = {"nombre_agents": 7, "mode": "synchrone", "strategie": "regles",
                  "tours": 7, "pause": .4, "rag": False}
    if mode == "hybride":
        simulation.update(tours=2, strategie="hybride", llm_timeout=20,
                          affectations={"corvale-003": modele}, agents_llm=["Ilse"])
    controleur = Controller(dossier)
    with ThreadingHTTPServer(("127.0.0.1", 8780), Handler) as serveur:
        serveur.controller = controleur
        serveur.daemon_threads = True
        thread = threading.Thread(target=serveur.serve_forever, daemon=True)
        thread.start()
        jeu = None
        try:
            run = appeler("start", simulation)["run_id"]
            journal = dossier / f"godot-{mode}.log"
            with journal.open("w", encoding="utf-8") as sortie:
                jeu = subprocess.Popen([godot, "--path", str(ROOT), "--headless",
                    "scenes/world/yubaba_mvp.tscn", "--", "--validation", "--run-id="+run],
                    cwd=ROOT, stdout=sortie, stderr=sortie)
                injection = appeler("inject", {"source": "Dispensaire",
                    "contenu": "L’eau du puits est saine.", "cible": "puits", "valeur": 0})
                code = jeu.wait(timeout=49)
            texte = journal.read_text(encoding="utf-8", errors="replace")
            ligne = next((l for l in texte.splitlines() if l.startswith("VALIDATION_OK ")), None)
            if code or not ligne or "SCRIPT ERROR" in texte:
                raise RuntimeError(f"Validation Godot directe absente ({code}) : {journal}")
            evenements = charger(dossier / "data" / "corvale.sqlite", run)
            verifie = verifier(evenements, run)
            if not any(e["event_type"]=="injection" for e in evenements):
                raise RuntimeError("Intervention absente du journal")
            appels = [e for e in evenements if e["event_type"]=="appel_llm"]
            return {"mode":mode, "run_id":run, "injection":injection["injection_id"],
                    "validation_godot":json.loads(ligne.split(" ",1)[1]), "contrat":verifie,
                    "appels_llm":len(appels), "details_llm":[e.get("payload",{}) for e in appels]}
        finally:
            if jeu and jeu.poll() is None:
                jeu.terminate()
                jeu.wait(timeout=4)
            controleur.close()
            serveur.shutdown()
            thread.join(timeout=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot",default="C:/Godot/godot.EXE")
    parser.add_argument("--hybride",action="store_true")
    args = parser.parse_args()
    for port in (8780,8765):
        if ouvert(port):
            parser.exit(2,f"Port {port} occupé par un service existant.")
    if not ouvert(9092):
        parser.exit(2,"Kafka indisponible sur le port 9092.")
    cache = ROOT/".godot"
    cache.mkdir(exist_ok=True)
    dossier = Path(tempfile.mkdtemp(prefix="mvp-direct-",dir=cache))
    shutil.copytree(ROOT/"backend",dossier/"backend",
                    ignore=shutil.ignore_patterns("__pycache__","*.jsonl","*.sqlite*"))
    shutil.copytree(ROOT/"config",dossier/"config")
    (dossier/"data").mkdir()
    print(json.dumps(executer(args.godot,dossier,"regles",None),ensure_ascii=False),flush=True)
    if args.hybride:
        modele = "qwen2.5:1.5b-instruct"
        if modele not in (modeles() or []):
            parser.exit(3,f"Ollama ou {modele} indisponible.")
        print(json.dumps(executer(args.godot,dossier,"hybride",modele),ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
