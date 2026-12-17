"""Socle plateforme (Kafka, stockage, indicateurs).

Le paquet local ``platform`` masque le module standard ``platform`` ; les
attributs absents sont donc délégués au module standard pour ne pas casser
les bibliothèques tierces (codecarbon, etc.) qui importent ``platform``.
"""

import importlib.util
import sysconfig
from pathlib import Path


def _charger_bibliotheque_standard():
    chemin = Path(sysconfig.get_paths()["stdlib"]) / "platform.py"
    spec = importlib.util.spec_from_file_location("_platform_stdlib", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_STDLIB = _charger_bibliotheque_standard()


def __getattr__(nom):
    return getattr(_STDLIB, nom)
