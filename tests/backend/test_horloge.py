"""Tests d'intégration — horloge simulée (sim_time au format J3 · 14:00)."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from simulation.core.horloge import SimTime, maintenant_utc


def test_simtime_parsing():
    """Parsing de sim_time au format 'J3 · 14:00'."""
    st = SimTime.parse("J3 · 14:00")
    assert st.jour == 3
    assert st.heure == 14
    assert st.minute == 0
    assert str(st) == "J3 · 14:00"
    assert st.to_minutes() == 3 * 24 * 60 + 14 * 60


def test_simtime_from_minutes():
    """Conversion minutes -> sim_time."""
    st = SimTime.from_minutes(3 * 24 * 60 + 14 * 60 + 30)
    assert st.jour == 3
    assert st.heure == 14
    assert st.minute == 30
    assert str(st) == "J3 · 14:30"


def test_simtime_invalide():
    """Rejet des formats invalides."""
    for invalide in ["J3 14:00", "3 · 14:00", "J3 · 14:60", "abc", ""]:
        try:
            SimTime.parse(invalide)
            assert False, f"Devrait lever ValueError pour {invalide!r}"
        except ValueError:
            pass


def test_maintenant_utc():
    """Horodatage UTC valide."""
    ts = maintenant_utc()
    assert "+00:00" in ts or ts.endswith("Z")


def test_simtime_roundtrip():
    """Parsing puis affichage retourne la même chaîne."""
    for s in ["J0 · 00:00", "J1 · 00:30", "J10 · 23:59", "J365 · 12:00"]:
        st = SimTime.parse(s)
        assert str(st) == s, f"Roundtrip échoué pour {s}"


if __name__ == "__main__":
    test_simtime_parsing()
    test_simtime_from_minutes()
    test_simtime_invalide()
    test_maintenant_utc()
    test_simtime_roundtrip()
    print("✅ Tous les tests horloge passent")
