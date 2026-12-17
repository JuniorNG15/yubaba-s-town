"""API locale : python backend/serveur.py (127.0.0.1:8780).

POST /api/start : configuration partielle ; 201 avec run_id.
POST /api/stop : {} ; 202, arrêt coopératif, sans attente du producteur.
POST /api/inject : source, contenu, cible, valeur ; 202 avec injection_id.
GET /api/state : dernier run, processus et progression publique filtrée.
Le moteur doit lire stop.request et inbox/*.json au prochain tour et écrire
progress.json par remplacement atomique. Une injection contient injection_id,
run_id, source, contenu, cible, valeur. Aucun accusé ne garantit son application.
"""

import json
import math
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

if __package__:
    from .affectations import id_habitant, valider_affectations
    from .config_adaptee import ConfigInvalide, construire_config
else:
    from affectations import id_habitant, valider_affectations
    from config_adaptee import ConfigInvalide, construire_config

ROOT = Path(__file__).resolve().parents[1]
TOPIC = "evenements-monde-v1"
MAX_BODY = 32 * 1024


class APIError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def strict_json(data):
    def constant(value):
        raise ValueError("Constante JSON interdite : " + value)

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Clé dupliquée : " + key)
            result[key] = value
        return result

    return json.loads(data, parse_constant=constant, object_pairs_hook=pairs)


def number(value, low, high):
    return type(value) in (int, float) and low <= value <= high and math.isfinite(value)


VALIDATORS = {
    "nombre_agents": lambda v: type(v) is int and 7 <= v <= 200,
    "mode": lambda v: v in ("synchrone", "asynchrone"),
    "strategie": lambda v: v in ("regles", "hybride"),
    "mode_social": lambda v: v in ("legacy", "social_v2"),
    "dialogues_ollama": lambda v: type(v) is bool,
    "mode_sanitaire": lambda v: v in ("historique", "etendu"),
    "objectif_tomas": lambda v: type(v) is bool,
    "routeur_laya": lambda v: type(v) is bool,
    "rag_routage": lambda v: v in ("aucun", "bm25", "vectoriel"),
    "demonstration_sociale": lambda v: v in ("objection", "sans_objection"),
    "rag": lambda v: type(v) is bool,
    "conversations": lambda v: type(v) is bool,
    "conversations_max": lambda v: type(v) is int and 1 <= v <= 100,
    "conversations_mode": lambda v: v in ("llm", "local"),
    "graine": lambda v: type(v) is int,
    "tours": lambda v: type(v) is int and 1 <= v <= 10000,
    "pause": lambda v: number(v, 0, 3600),
    "beta": lambda v: number(v, 0, 1),
    "gamma": lambda v: number(v, 0, 1),
    "delai_bulletin": lambda v: type(v) is int and v >= 0,
    "politique": lambda v: v in ("aucune", "ecole2", "marche3", "marche2", "marche1", "ecole_marche2"),
    "llm_timeout": lambda v: number(v, 0.001, 3600),
    "llm_reessai_tours": lambda v: type(v) is int and v >= 1,
    "secondes_par_tour": lambda v: number(v, 0.001, 10),
    "delai_decision": lambda v: number(v, 0.001, 3600),
    "workers": lambda v: type(v) is int and 1 <= v <= 2,
    "agents_llm": lambda v: isinstance(v, list) and all(
        isinstance(s, str) and 0 < len(s.strip()) <= 128 for s in v),
    "affectations": lambda v: isinstance(v, dict),
    "relations_individuelles": lambda v: type(v) is bool,
    "economie_fermetures": lambda v: type(v) is bool,
    "decisions_sur_evenement": lambda v: type(v) is bool,
}


def validate_config(config, *, complete=False):
    if not isinstance(config, dict):
        raise APIError(400, "La configuration doit être un objet JSON")
    for key, value in config.items():
        if key not in VALIDATORS:
            raise APIError(400, "Clé de configuration interdite : " + key)
        if not VALIDATORS[key](value):
            raise APIError(400, "Valeur de configuration invalide : " + key)
    if "affectations" in config:
        ids = None
        if complete:
            ids = {id_habitant(i) for i in range(1, config.get("nombre_agents", 7) + 1)}
        try:
            valider_affectations(config["affectations"], ids)
        except ValueError as exc:
            raise APIError(400, str(exc)) from exc
    sanitaire_social = config.get("mode_sanitaire") == "etendu" and config.get("mode_social") == "social_v2"
    affectations_llm = any(v != "regles" for v in config.get("affectations", {}).values())
    if complete and config.get("objectif_tomas") and config.get("mode_sanitaire") != "etendu":
        raise APIError(400, "L’objectif de Tomas requiert le mode sanitaire étendu")
    if complete and config.get("mode_sanitaire") == "etendu" and (
            config.get("mode", "synchrone") != "synchrone"
            or config.get("strategie", "regles") != "regles" or config.get("rag", False)
            or "demonstration_sociale" in config
            or (not sanitaire_social and affectations_llm)):
        raise APIError(400, "Santé étendue requiert Règles synchrones sans RAG ni démonstration prédéfinie")
    if complete and config.get("dialogues_ollama") and (
            config.get("mode_social") != "social_v2" or "demonstration_sociale" in config):
        raise APIError(400, "Les dialogues Ollama requièrent un mode V2 manuel")
    if complete and config.get("mode_social") == "social_v2":
        if (config.get("mode", "synchrone") != "synchrone"
                or config.get("strategie", "regles") != "regles"
                or ("demonstration_sociale" in config and config.get("nombre_agents", 7) != 7)
                or config.get("rag", False)
                or (not sanitaire_social and affectations_llm)):
            raise APIError(400, "Social V2 requiert Règles, Synchrone, aucun RAG et sept habitants pour la démonstration")
    elif complete and "demonstration_sociale" in config:
        raise APIError(400, "La démonstration requiert social_v2")
    if complete and config.get("routeur_laya") and (
            config.get("mode", "synchrone") != "synchrone"
            or config.get("strategie", "regles") != "regles" or config.get("rag")
            or config.get("mode_sanitaire", "historique") != "historique"
            or config.get("mode_social", "legacy") != "legacy"
            or config.get("affectations") or config.get("decisions_sur_evenement")):
        raise APIError(400, "Laya requiert le parcours expérimental synchrone sans autre stratégie active")
    if complete and "rag_routage" in config and not config.get("routeur_laya"):
        raise APIError(400, "rag_routage requiert le routeur Laya")
    return config


def ensure_topic():
    """Vérifie Kafka réellement, y compris après une création concurrente."""
    try:
        from confluent_kafka.admin import AdminClient, NewTopic
        admin = AdminClient({"bootstrap.servers": os.environ.get(
            "KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")})
        metadata = admin.list_topics(timeout=3)
        if TOPIC not in metadata.topics:
            try:
                admin.create_topics(
                    [NewTopic(TOPIC, num_partitions=1, replication_factor=1)],
                    request_timeout=3,
                )[TOPIC].result(timeout=3)
            except Exception:
                # Une autre application a pu créer le topic ; la métadonnée tranche.
                pass
        topic = admin.list_topics(TOPIC, timeout=3).topics.get(TOPIC)
        if topic is None or topic.error or len(topic.partitions) != 1:
            raise RuntimeError("Le topic doit posséder exactement une partition")
    except Exception as exc:
        raise APIError(503, "Kafka indisponible ou topic invalide") from exc


def atomic_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


class Controller:
    def __init__(self, root=ROOT):
        self.root = Path(root).resolve()
        self.lock = threading.RLock()
        self.run_id = None
        self.directory = None
        self.children = {}
        self.stopping = False
        self.closed = False

    def active(self):
        return "producteur" in self.children and self.children["producteur"].poll() is None

    def spawn(self, name, arguments, module=None):
        """Lance un script backend ou un module (moteur adapté) avec PYTHONPATH."""
        if module:
            commande = [sys.executable, "-m", module, *arguments]
            cle = "producteur"
        else:
            commande = [sys.executable, str(self.root / "backend" / (name + ".py")), *arguments]
            cle = "producteur" if name == "producteur_monde" else name
        environ = os.environ.copy()
        environ["PYTHONPATH"] = str(self.root) + os.pathsep + environ.get("PYTHONPATH", "")
        environ.setdefault("PYTHONUNBUFFERED", "1")
        with (self.directory / (name + ".stdout.log")).open("ab") as out, (
            self.directory / (name + ".stderr.log")
        ).open("ab") as err:
            child = subprocess.Popen(
                commande,
                cwd=str(self.root), stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                shell=False, env=environ,
            )
        self.children[cle] = child

    def attendre_pont(self, timeout=8.0):
        """Attend que le pont soit calé en fin de topic avant de lancer le moteur.

        Évite que les premiers événements du run soient publiés avant que le
        consommateur du pont ne soit positionné. Le pont écrit PONT_PRET dans
        son journal une fois le consommateur assigné et positionné.
        """
        journal = self.directory / "pont.stdout.log"
        limite = time.monotonic() + timeout
        while time.monotonic() < limite:
            pont = self.children.get("pont")
            if pont is not None and pont.poll() is not None:
                return
            try:
                if "PONT_PRET" in journal.read_text(encoding="utf-8", errors="ignore"):
                    return
            except OSError:
                pass
            time.sleep(0.1)

    def retire_children(self, timeout=2):
        """Seulement nos handles Popen ; aucune recherche de PID ou de port."""
        for child in self.children.values():
            if child.poll() is None:
                child.terminate()
        deadline = time.monotonic() + timeout
        for child in self.children.values():
            if child.poll() is None:
                try:
                    child.wait(timeout=max(0, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    child.kill()
        self.children = {}

    def start(self, partial):
        validate_config(partial)
        with self.lock:
            if self.closed:
                raise APIError(503, "Serveur en cours d'arrêt")
            if self.active():
                raise APIError(409, "Un run est déjà actif")
            try:
                config = strict_json((self.root / "config/demo.json").read_text(encoding="utf-8"))
                validate_config(config, complete=True)
            except (OSError, ValueError, APIError) as exc:
                raise APIError(500, "Configuration demo.json invalide ou illisible") from exc
            config = dict(config, **partial)
            validate_config(config, complete=True)
            ensure_topic()
            self.retire_children()
            self.run_id = str(uuid4())
            self.directory = self.root / "data/runs" / self.run_id
            self.directory.mkdir(parents=True)
            (self.directory / "inbox").mkdir()
            path = self.directory / "config_api.json"
            atomic_json(path, config)
            try:
                config_moteur = construire_config(config)
            except ConfigInvalide as exc:
                raise APIError(400, str(exc)) from exc
            moteur_path = self.directory / "config_moteur.json"
            atomic_json(moteur_path, config_moteur)
            self.stopping = False
            try:
                self.spawn("pont", ["--topic", TOPIC, "--run-id", self.run_id])
                self.attendre_pont()
                self.spawn(
                    "moteur",
                    ["--config", str(moteur_path), "--run-id", self.run_id,
                     "--dossier-run", str(self.directory)],
                    module="simulation.core.main",
                )
                if any(p.poll() is not None for p in self.children.values()):
                    raise OSError("Un enfant a quitté pendant le démarrage")
            except Exception as exc:
                self.retire_children()
                raise APIError(503, "Impossible de démarrer les processus enfants") from exc
            return {"run_id": self.run_id, "status": "started"}

    def stop(self):
        with self.lock:
            if not self.active():
                raise APIError(409, "Aucun run actif")
            (self.directory / "stop.request").touch()
            self.stopping = True
            return {"run_id": self.run_id, "status": "stopping"}

    def inject(self, payload):
        if not isinstance(payload, dict) or set(payload) != {"source", "contenu", "cible", "valeur"}:
            raise APIError(400, "Injection attendue : source, contenu, cible, valeur")
        for key, limit in (("source", 256), ("contenu", 4000)):
            if not isinstance(payload[key], str) or not 0 < len(payload[key].strip()) <= limit:
                raise APIError(400, "Texte invalide : " + key)
        if payload["cible"] not in ("puits", "contact") or not number(payload["valeur"], 0, 1):
            raise APIError(400, "cible doit être puits/contact et valeur entre 0 et 1")
        with self.lock:
            if not self.active() or self.stopping:
                raise APIError(409, "Aucun run acceptant les injections")
            injection_id = str(uuid4())
            atomic_json(self.directory / "inbox" / (injection_id + ".json"),
                        dict(payload, run_id=self.run_id, injection_id=injection_id))
            return {"run_id": self.run_id, "injection_id": injection_id, "status": "queued"}

    def state(self):
        with self.lock:
            processes = {}
            for name, child in self.children.items():
                code = child.poll()
                processes[name] = {"running": code is None, "code": code}
            progress = {}
            if self.directory:
                try:
                    path = self.directory / "progress.json"
                    with path.open("rb") as stream:
                        raw = stream.read(MAX_BODY + 1)
                    if len(raw) > MAX_BODY:
                        raise ValueError("Progression trop grande")
                    data = strict_json(raw)
                    # Pas de textes libres, chemins, logs, configuration ou données agents.
                    if isinstance(data, dict):
                        for key in ("tour", "tours", "evenements", "agents", "elapsed", "progression"):
                            if number(data.get(key), 0, 1e15):
                                progress[key] = data[key]
                        if data.get("status") in ("starting", "running", "stopping", "stopped", "finished", "error"):
                            progress["status"] = data["status"]
                except (OSError, ValueError, TypeError, RecursionError):
                    pass
            return {"run_id": self.run_id, "active": self.active(),
                    "stopping": self.stopping, "processes": processes, "progress": progress}

    def close(self):
        with self.lock:
            deadline = time.monotonic() + 2
            self.closed = True
            if self.active():
                try:
                    (self.directory / "stop.request").touch()
                except OSError:
                    pass
                try:
                    self.children["producteur"].wait(timeout=2)
                except subprocess.TimeoutExpired:
                    pass
            self.retire_children(timeout=max(0, deadline - time.monotonic()))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def reply(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        if self.headers.get("Transfer-Encoding"):
            raise APIError(400, "Transfer-Encoding non supporté")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit():
            raise APIError(400, "Content-Length requis et unique")
        normalized = lengths[0].lstrip("0") or "0"
        if len(normalized) > len(str(MAX_BODY)):
            raise APIError(413, "Corps limité à 32 KiB")
        length = int(normalized)
        if length > MAX_BODY + 1:
            raise APIError(413, "Corps limité à 32 KiB")
        self.connection.settimeout(2)
        try:
            raw = self.rfile.read(length)
        except OSError as exc:
            raise APIError(400, "Corps incomplet") from exc
        # Sur Windows, fermer la socket avec un corps borné encore en attente
        # peut réinitialiser la connexion avant la réception du statut HTTP.
        if length > MAX_BODY:
            raise APIError(413, "Corps limité à 32 KiB")
        if self.headers.get_content_type() != "application/json":
            raise APIError(415, "Content-Type application/json requis")
        try:
            if len(raw) != length:
                raise ValueError("Corps incomplet")
            payload = strict_json(raw.decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError, OSError) as exc:
            raise APIError(400, "Corps JSON invalide ou incomplet") from exc
        if not isinstance(payload, dict):
            raise APIError(400, "Objet JSON requis")
        return payload

    def dispatch(self):
        try:
            controller = self.server.controller
            if self.path == "/api/state" and self.command == "GET":
                self.reply(200, controller.state())
                return
            if self.path not in ("/api/start", "/api/stop", "/api/inject", "/api/state"):
                raise APIError(404, "Endpoint inconnu")
            if self.command != "POST" or self.path == "/api/state":
                raise APIError(405, "Méthode non autorisée")
            payload = self.body()
            if self.path == "/api/start":
                self.reply(201, controller.start(payload))
            elif self.path == "/api/inject":
                self.reply(202, controller.inject(payload))
            else:
                if payload:
                    raise APIError(400, "Le corps stop doit être {}")
                self.reply(202, controller.stop())
        except APIError as exc:
            self.reply(exc.status, {"error": str(exc)})
        except Exception:
            self.reply(500, {"error": "Erreur interne de lecture, écriture ou processus"})

    do_GET = dispatch
    do_POST = dispatch
    do_PUT = dispatch
    do_DELETE = dispatch


def main():
    controller = Controller()
    try:
        with ThreadingHTTPServer(("0.0.0.0", 8780), Handler) as server:
            server.controller = controller
            server.daemon_threads = True
            print("API prête sur http://0.0.0.0:8780", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        controller.close()


if __name__ == "__main__":
    main()
