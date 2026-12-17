"""Lanceur de tous les tests d'intégration backend.

Importe chaque module, exécute réellement ses fonctions ``test_*`` (les tests
historiques sont de simples fonctions) et les éventuelles classes ``TestCase``.
Le simple import ne compte plus comme un succès.
"""

import importlib
import inspect
import os
import sys
import traceback
import unittest

MODULES = [
    "tests.backend.test_horloge",
    "tests.backend.test_etat_agent",
    "tests.backend.test_router",
    "tests.backend.test_laya_client",
    "tests.backend.test_contrat",
    "tests.backend.test_monde",
    "tests.backend.test_plateforme",
    "tests.backend.test_conversations",
    "tests.backend.test_rag",
    "tests.backend.test_config_adaptee",
    "tests.backend.test_adaptateur",
]


def _executer_module(module) -> tuple[int, int]:
    succes = 0
    echecs = 0
    for nom, obj in sorted(vars(module).items()):
        if (nom.startswith("test_") and inspect.isfunction(obj)
                and obj.__module__ == module.__name__):
            try:
                obj()
                succes += 1
                print(f"  OK {nom}")
            except Exception:
                echecs += 1
                print(f"  ECHEC {nom}")
                traceback.print_exc()
    suite = unittest.TestLoader().loadTestsFromModule(module)
    if suite.countTestCases():
        resultat = unittest.TextTestRunner(verbosity=1).run(suite)
        succes += resultat.testsRun - len(resultat.failures) - len(resultat.errors)
        echecs += len(resultat.failures) + len(resultat.errors)
    return succes, echecs


total_succes = 0
total_echecs = 0

for nom_test in MODULES:
    print(f"\n{nom_test}")
    try:
        module = importlib.import_module(nom_test)
    except Exception:
        total_echecs += 1
        print("  ECHEC import")
        traceback.print_exc()
        continue
    s, e = _executer_module(module)
    total_succes += s
    total_echecs += e

print(f"\n{total_succes} réussis, {total_echecs} échoués")
sys.exit(1 if total_echecs else 0)
