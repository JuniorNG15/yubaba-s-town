"""Lanceur de tous les tests d'intégration backend."""

import sys
import os

tests = [
    "tests.backend.test_horloge",
    "tests.backend.test_etat_agent",
    "tests.backend.test_router",
    "tests.backend.test_laya_client",
    "tests.backend.test_contrat",
    "tests.backend.test_monde",
]

succès = 0
échecs = 0

for nom_test in tests:
    try:
        mod = __import__(nom_test, fromlist=["*"])
        if hasattr(mod, "__name__"):
            pass
        succès += 1
        print(f"✅ {nom_test}")
    except Exception as exc:
        échecs += 1
        print(f"❌ {nom_test} : {exc}")

print(f"\n{succès} réussis, {échecs} échoués sur {len(tests)} modules")
sys.exit(1 if échecs else 0)
