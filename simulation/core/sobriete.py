"""Instrumentation CodeCarbon — suivi énergie/carbone pour les appels LLM et les runs de simulation.

Fournit :
- CarbonTrackerLLM : enveloppe autour d'un appel LLM (system1/system2) pour mesurer énergie et CO2
- CarbonTrackerRun : enveloppe autour d'un run complet de simulation
- SobrieteMetrics : agrégation des métriques (appels, tokens, énergie, carbone)
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

try:
    from codecarbon import EmissionsTracker
    CODECARBON_DISPONIBLE = True
except ImportError:
    CODECARBON_DISPONIBLE = False


@dataclass
class MesureLLM:
    """Résultat d'une mesure LLM individuelle."""
    modele: str
    tier: str  # "S1" ou "S2"
    tokens_entree: int = 0
    tokens_sortie: int = 0
    duree_ms: int = 0
    energie_kwh: float = 0.0
    carbone_kgco2: float = 0.0
    succes: bool = False


@dataclass
class MesureRun:
    """Résultat d'une mesure de run complet."""
    run_id: str
    nb_tours: int
    nb_agents: int
    mode: str  # "sync" ou "async"
    appels_s1: int = 0
    appels_s2: int = 0
    replis_s2: int = 0
    tokens_entree_total: int = 0
    tokens_sortie_total: int = 0
    energie_kwh_total: float = 0.0
    carbone_kgco2_total: float = 0.0
    duree_reelle_s: float = 0.0


class CarbonTrackerLLM:
    """Enveloppe CodeCarbon pour un appel LLM.

    Si CodeCarbon n'est pas installé, retourne des zéros sans lever d'exception.
    """

    def __init__(self, modele: str, tier: str):
        self.modele = modele
        self.tier = tier
        self.tracker: Optional[Any] = None
        self.mesure = MesureLLM(modele=modele, tier=tier)
        self._debut: Optional[float] = None

    def __enter__(self) -> "CarbonTrackerLLM":
        self._debut = time.monotonic()
        if CODECARBON_DISPONIBLE:
            try:
                self.tracker = EmissionsTracker(
                    measure_power_secs=1,
                    save_to_file=False,
                    log_level="error",
                )
                self.tracker.start()
            except Exception:
                self.tracker = None
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        duree_ms = int((time.monotonic() - (self._debut or 0)) * 1000)
        self.mesure.duree_ms = duree_ms
        self.mesure.succes = exc_type is None

        if self.tracker is not None:
            try:
                emissions = self.tracker.stop()
                # emissions est en kgCO2
                self.mesure.carbone_kgco2 = float(emissions) if emissions else 0.0
                # Estimation énergie kWh (approximation : 1 kWh ≈ 0.5 kgCO2 selon le mix)
                self.mesure.energie_kwh = self.mesure.carbone_kgco2 / 0.5 if self.mesure.carbone_kgco2 > 0 else 0.0
            except Exception:
                self.mesure.energie_kwh = 0.0
                self.mesure.carbone_kgco2 = 0.0

        return False  # ne pas supprimer l'exception


class CarbonTrackerRun:
    """Enveloppe CodeCarbon pour un run complet de simulation."""

    def __init__(self, run_id: str, nb_tours: int, nb_agents: int, mode: str):
        self.run_id = run_id
        self.nb_tours = nb_tours
        self.nb_agents = nb_agents
        self.mode = mode
        self.tracker: Optional[Any] = None
        self.mesure = MesureRun(
            run_id=run_id,
            nb_tours=nb_tours,
            nb_agents=nb_agents,
            mode=mode,
        )
        self._debut: Optional[float] = None

    def __enter__(self) -> "CarbonTrackerRun":
        self._debut = time.monotonic()
        if CODECARBON_DISPONIBLE:
            try:
                self.tracker = EmissionsTracker(
                    measure_power_secs=1,
                    save_to_file=False,
                    log_level="error",
                )
                self.tracker.start()
            except Exception:
                self.tracker = None
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.mesure.duree_reelle_s = time.monotonic() - (self._debut or 0)

        if self.tracker is not None:
            try:
                emissions = self.tracker.stop()
                self.mesure.carbone_kgco2_total = float(emissions) if emissions else 0.0
                self.mesure.energie_kwh_total = (
                    self.mesure.carbone_kgco2_total / 0.5
                    if self.mesure.carbone_kgco2_total > 0
                    else 0.0
                )
            except Exception:
                self.mesure.energie_kwh_total = 0.0
                self.mesure.carbone_kgco2_total = 0.0

        return False


class SobrieteMetrics:
    """Agrégateur de métriques de sobriété pour un run."""

    def __init__(self):
        self.mesures_llm: list[MesureLLM] = []
        self.mesure_run: Optional[MesureRun] = None

    def ajouter_llm(self, mesure: MesureLLM):
        self.mesures_llm.append(mesure)

    def set_run(self, mesure: MesureRun):
        self.mesure_run = mesure

    @property
    def nb_appels_s1(self) -> int:
        return sum(1 for m in self.mesures_llm if m.tier == "S1")

    @property
    def nb_appels_s2(self) -> int:
        return sum(1 for m in self.mesures_llm if m.tier == "S2")

    @property
    def nb_replis_s2(self) -> int:
        return self.mesure_run.replis_s2 if self.mesure_run else 0

    @property
    def tokens_entree_total(self) -> int:
        return sum(m.tokens_entree for m in self.mesures_llm)

    @property
    def tokens_sortie_total(self) -> int:
        return sum(m.tokens_sortie for m in self.mesures_llm)

    @property
    def energie_kwh_total(self) -> float:
        return sum(m.energie_kwh for m in self.mesures_llm)

    @property
    def carbone_kgco2_total(self) -> float:
        return sum(m.carbone_kgco2 for m in self.mesures_llm)

    @property
    def energie_moyenne_par_appel_kwh(self) -> float:
        n = len(self.mesures_llm)
        return self.energie_kwh_total / n if n > 0 else 0.0

    @property
    def carbone_moyen_par_appel_kgco2(self) -> float:
        n = len(self.mesures_llm)
        return self.carbone_kgco2_total / n if n > 0 else 0.0

    def to_dict(self) -> dict[str, Any]:
        run = self.mesure_run
        return {
            "run_id": run.run_id if run else None,
            "nb_tours": run.nb_tours if run else 0,
            "nb_agents": run.nb_agents if run else 0,
            "mode": run.mode if run else None,
            # Les compteurs du run priment sur les mesures LLM individuelles :
            # les décisions S1 à règles ne produisent pas de mesure LLM.
            "appels_s1": run.appels_s1 if run else self.nb_appels_s1,
            "appels_s2": run.appels_s2 if run else self.nb_appels_s2,
            "replis_s2": self.nb_replis_s2,
            "tokens_entree_total": run.tokens_entree_total if run else self.tokens_entree_total,
            "tokens_sortie_total": run.tokens_sortie_total if run else self.tokens_sortie_total,
            "energie_kwh_total": round(self.energie_kwh_total, 6),
            "carbone_kgco2_total": round(self.carbone_kgco2_total, 6),
            "energie_moyenne_par_appel_kwh": round(self.energie_moyenne_par_appel_kwh, 6),
            "carbone_moyen_par_appel_kgco2": round(self.carbone_moyen_par_appel_kgco2, 6),
            "duree_reelle_s": round(run.duree_reelle_s, 3) if run else 0.0,
            "codecarbon_disponible": CODECARBON_DISPONIBLE,
        }


# Instance globale (singleton léger) pour le run courant
_metrics_courant: Optional[SobrieteMetrics] = None


def demarrer_metrics(run_id: str, nb_tours: int, nb_agents: int, mode: str) -> SobrieteMetrics:
    """Initialise les métriques de sobriété pour un nouveau run."""
    global _metrics_courant
    _metrics_courant = SobrieteMetrics()
    return _metrics_courant


def get_metrics() -> Optional[SobrieteMetrics]:
    """Retourne les métriques du run courant."""
    return _metrics_courant


def codecarbon_disponible() -> bool:
    return CODECARBON_DISPONIBLE
