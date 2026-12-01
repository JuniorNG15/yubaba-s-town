"""Tests locaux : python -m unittest backend.test_serveur -v. Aucun Kafka réel."""
import concurrent.futures
import http.client
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from backend import serveur


class FakeChild:
    def __init__(self):
        self.code = None
        self.terminated = False
        self.killed = False

    def poll(self):
        return self.code

    def terminate(self):
        self.terminated = True
        self.code = -15

    def kill(self):
        self.killed = True
        self.code = -9

    def wait(self, timeout):
        if self.code is None:
            raise subprocess.TimeoutExpired("fake", timeout)
        return self.code


class APITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "config").mkdir()
        (self.root / "config/demo.json").write_text(
            json.dumps({"tours": 40, "pause": 0.15, "rag": False}), encoding="utf-8")
        self.controller = serveur.Controller(self.root)
        self.kafka_patch = patch.object(serveur, "ensure_topic")
        self.kafka = self.kafka_patch.start()
        self.popen_patch = patch.object(serveur.subprocess, "Popen", side_effect=lambda *a, **kw: FakeChild())
        self.popen = self.popen_patch.start()
        self.server = serveur.ThreadingHTTPServer(("127.0.0.1", 0), serveur.Handler)
        self.server.controller = self.controller
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.controller.close()
        self.popen_patch.stop()
        self.kafka_patch.stop()
        self.temp.cleanup()

    def request(self, method, path, payload=None, raw=None, headers=None):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        body = raw if raw is not None else json.dumps(payload).encode() if payload is not None else None
        conn.request(method, path, body, headers or {"Content-Type": "application/json"})
        response = conn.getresponse()
        result = response.status, json.loads(response.read())
        conn.close()
        return result

    def test_lifecycle_and_protocol(self):
        self.assertEqual(self.request("GET", "/api/state")[1]["active"], False)
        code, result = self.request("POST", "/api/start", {"tours": 3, "nombre_agents": 7, "mode": "synchrone"})
        self.assertEqual(code, 201)
        run_id = result["run_id"]
        directory = self.root / "data/runs" / run_id
        config = json.loads((directory / "config_api.json").read_text())
        self.assertEqual(config["tours"], 3)
        self.assertEqual(config["pause"], 0.15)
        commands = [c.args[0] for c in self.popen.call_args_list]
        self.assertEqual(commands[0][-4:], ["--topic", serveur.TOPIC, "--run-id", run_id])
        self.assertNotIn("--topic", commands[1])
        for call in self.popen.call_args_list:
            self.assertFalse(call.kwargs["shell"])
            self.assertTrue(call.kwargs["stdout"].closed)
        self.assertEqual(self.request("POST", "/api/start", {})[0], 409)
        payload = {"source": "Mara", "contenu": "Rumeur", "cible": "puits", "valeur": 0.5}
        code, queued = self.request("POST", "/api/inject", payload)
        self.assertEqual(code, 202)
        injection = json.loads((directory / "inbox" / (queued["injection_id"] + ".json")).read_text())
        self.assertEqual(injection["run_id"], run_id)
        serveur.atomic_json(directory / "progress.json", {"tour": 2, "tours": 3, "secret": "token", "status": "running"})
        state = self.request("GET", "/api/state")[1]
        self.assertEqual(state["progress"], {"tour": 2, "tours": 3, "status": "running"})
        producer = self.controller.children["producteur"]
        bridge = self.controller.children["pont"]
        self.assertEqual(self.request("POST", "/api/stop", {})[0], 202)
        self.assertTrue((directory / "stop.request").exists())
        self.assertFalse(producer.terminated)
        self.assertEqual(self.request("POST", "/api/inject", payload)[0], 409)
        self.assertEqual(self.request("POST", "/api/start", {})[0], 409)
        producer.code = 0
        state = self.request("GET", "/api/state")[1]
        self.assertEqual(state["processes"]["producteur"], {"running": False, "code": 0})
        code, second = self.request("POST", "/api/start", {})
        self.assertEqual(code, 201)
        self.assertNotEqual(second["run_id"], run_id)
        self.assertTrue(bridge.terminated)
        self.assertEqual(self.popen.call_count, 4)

    def test_bad_requests(self):
        invalid = [{"nombre_agents": 6}, {"nombre_agents": True}, {"mode": "autre"},
                   {"tours": 10001}, {"tours": 0}, {"tours": True}, {"rag": 1},
                   {"graine": 1.2}, {"pause": -1}, {"beta": 2}, {"strategie": "x"},
                   {"bootstrap": "remote"}, {"agents_llm": "Ilse"},
                   {"relations_individuelles": 1}, {"economie_fermetures": 1},
                   {"decisions_sur_evenement": 1}, []]
        for payload in invalid:
            with self.subTest(payload=payload):
                self.assertEqual(self.request("POST", "/api/start", payload)[0], 400)
        for raw in (b'{', b'{"pause":NaN}', b'{"tours":2,"tours":3}', b'\xff'):
            self.assertEqual(self.request("POST", "/api/start", raw=raw)[0], 400)
        self.assertEqual(self.request("POST", "/api/start", raw=b" " * (serveur.MAX_BODY + 1))[0], 413)
        self.assertEqual(self.request("POST", "/api/start", {}, headers={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.request("GET", "/unknown")[0], 404)
        self.assertEqual(self.request("GET", "/api/start")[0], 405)
        self.assertEqual(self.request("POST", "/api/stop", {})[0], 409)
        self.assertEqual(self.request("POST", "/api/stop", {"run_id": "x"})[0], 400)
        self.popen.assert_not_called()

    def test_affectations_par_identifiant(self):
        for affectations in (None, {"corvale-008": "regles"}, {"corvale-001": "inconnu"}):
            with self.subTest(affectations=affectations):
                self.assertEqual(self.request("POST", "/api/start", {"affectations": affectations})[0], 400)
        self.kafka.assert_not_called()
        affectations = {"corvale-008": "qwen2.5:7b-instruct"}
        code, result = self.request("POST", "/api/start", {
            "nombre_agents": 8, "affectations": affectations, "relations_individuelles": True,
            "economie_fermetures": True,
            "decisions_sur_evenement": True,
        })
        self.assertEqual(code, 201)
        chemin = self.root / "data/runs" / result["run_id"] / "config_api.json"
        config = json.loads(chemin.read_text(encoding="utf-8"))
        self.assertEqual(config["affectations"], affectations)
        self.assertIs(config["relations_individuelles"], True)
        self.assertIs(config["economie_fermetures"], True)
        self.assertIs(config["decisions_sur_evenement"], True)

    def test_injection_validation(self):
        payload = dict(source="Mara", contenu="Texte", cible="contact", valeur=1)
        self.assertEqual(self.request("POST", "/api/inject", payload)[0], 409)
        self.request("POST", "/api/start", {})
        for change in ({"source": " "}, {"contenu": 42}, {"cible": "x"},
                       {"valeur": True}, {"valeur": -0.1}, {"valeur": 1.1}, {"extra": 1}):
            self.assertEqual(self.request("POST", "/api/inject", dict(payload, **change))[0], 400)
        self.assertEqual(list((self.controller.directory / "inbox").iterdir()), [])

    def test_concurrent_starts(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.request("POST", "/api/start", {})[0], range(2)))
        self.assertEqual(sorted(results), [201, 409])
        self.assertEqual(self.popen.call_count, 2)

    def test_failures_are_not_successes(self):
        self.kafka.side_effect = serveur.APIError(503, "Kafka indisponible")
        self.assertEqual(self.request("POST", "/api/start", {})[0], 503)
        self.popen.assert_not_called()
        self.assertIsNone(self.controller.run_id)
        self.kafka.side_effect = None
        bridge = FakeChild()
        self.popen.side_effect = [bridge, OSError("private path")]
        code, result = self.request("POST", "/api/start", {})
        self.assertEqual(code, 503)
        self.assertNotIn("private", str(result))
        self.assertTrue(bridge.terminated)
        self.assertFalse(self.controller.active())

    def test_corrupt_progress_and_configuration(self):
        self.request("POST", "/api/start", {})
        (self.controller.directory / "progress.json").write_text("{")
        self.assertEqual(self.request("GET", "/api/state")[1]["progress"], {})
        self.controller.children["producteur"].code = 1
        (self.root / "config/demo.json").write_text('{"secret": "x"}')
        self.assertEqual(self.request("POST", "/api/start", {})[0], 500)

    def test_close_requests_cooperative_stop_and_only_owned_children(self):
        self.request("POST", "/api/start", {})
        children = list(self.controller.children.values())
        self.controller.close()
        self.assertTrue((self.controller.directory / "stop.request").exists())
        self.assertTrue(all(child.terminated for child in children))
        self.assertEqual(self.request("POST", "/api/start", {})[0], 503)

    def test_force_kill_after_timeout(self):
        child = FakeChild()
        child.terminate = Mock()  # enfant bloqué même après terminate
        self.controller.children = {"pont": child}
        self.controller.retire_children(timeout=0)
        self.assertTrue(child.killed)

    def test_body_framing(self):
        for headers, expected in (([("Content-Length", "0"), ("Content-Length", "0")], 400),
                                  ([("Transfer-Encoding", "chunked")], 400),
                                  ([("Content-Length", "9" * 5000)], 413),
                                  ([], 400)):
            conn = http.client.HTTPConnection(*self.server.server_address, timeout=5)
            conn.putrequest("POST", "/api/start")
            conn.putheader("Content-Type", "application/json")
            for key, value in headers:
                conn.putheader(key, value)
            conn.endheaders()
            response = conn.getresponse()
            self.assertEqual(response.status, expected)
            response.read()
            conn.close()

    def test_child_immediate_exit_and_write_failure(self):
        dead = FakeChild()
        dead.code = 1
        self.popen.side_effect = [dead, FakeChild()]
        self.assertEqual(self.request("POST", "/api/start", {})[0], 503)
        self.assertFalse(self.controller.active())
        with patch.object(serveur, "atomic_json", side_effect=OSError("private filename")):
            code, payload = self.request("POST", "/api/start", {})
        self.assertEqual(code, 500)
        self.assertNotIn("private filename", str(payload))


class KafkaTests(unittest.TestCase):
    def test_real_admin_contract_with_mock_module(self):
        admin = Mock()
        topic = SimpleNamespace(error=None, partitions={0: object()})
        admin.list_topics.side_effect = [SimpleNamespace(topics={}), SimpleNamespace(topics={serveur.TOPIC: topic})]
        future = Mock()
        admin.create_topics.return_value = {serveur.TOPIC: future}
        module = SimpleNamespace(AdminClient=Mock(return_value=admin), NewTopic=Mock())
        with patch.dict("sys.modules", {"confluent_kafka.admin": module}):
            serveur.ensure_topic()
        module.NewTopic.assert_called_once_with(serveur.TOPIC, num_partitions=1, replication_factor=1)
        future.result.assert_called_once_with(timeout=3)

    def test_unavailable_and_wrong_partition_count(self):
        for metadata in (RuntimeError("offline"), SimpleNamespace(topics={serveur.TOPIC: SimpleNamespace(error=None, partitions={0: 0, 1: 1})})):
            admin = Mock()
            if isinstance(metadata, Exception):
                admin.list_topics.side_effect = metadata
            else:
                admin.list_topics.return_value = metadata
            module = SimpleNamespace(AdminClient=Mock(return_value=admin), NewTopic=Mock())
            with patch.dict("sys.modules", {"confluent_kafka.admin": module}):
                with self.assertRaises(serveur.APIError) as caught:
                    serveur.ensure_topic()
                self.assertEqual(caught.exception.status, 503)


if __name__ == "__main__":
    unittest.main()
