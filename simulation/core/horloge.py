"""Horloge simulée au format J3 · 14:00.

sim_time est une chaîne lisible « J{jour} · {HH:MM} ».
processed_at reste un horodatage UTC ISO8601.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone

_JOUR_RE = re.compile(r"^J(\d+)\s*·\s*(\d{1,2}):(\d{2})$")


@dataclass(frozen=True)
class SimTime:
    jour: int
    heure: int
    minute: int

    def __str__(self) -> str:
        return f"J{self.jour} · {self.heure:02d}:{self.minute:02d}"

    def to_minutes(self) -> int:
        return self.jour * 24 * 60 + self.heure * 60 + self.minute

    @classmethod
    def from_minutes(cls, total_minutes: int) -> "SimTime":
        jour = total_minutes // (24 * 60)
        reste = total_minutes % (24 * 60)
        heure = reste // 60
        minute = reste % 60
        return cls(jour=jour, heure=heure, minute=minute)

    @classmethod
    def parse(cls, valeur: str) -> "SimTime":
        m = _JOUR_RE.match(valeur.strip())
        if not m:
            raise ValueError(f"sim_time invalide (attendu 'J3 · 14:00') : {valeur!r}")
        jour, heure, minute = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if not 0 <= heure <= 23:
            raise ValueError(f"Heure invalide (0-23) : {heure} dans {valeur!r}")
        if not 0 <= minute <= 59:
            raise ValueError(f"Minute invalide (0-59) : {minute} dans {valeur!r}")
        return cls(jour=jour, heure=heure, minute=minute)


def maintenant_utc() -> str:
    return datetime.now(timezone.utc).isoformat()
