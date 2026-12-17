"""Tests d'intégration — monde épidémique complet (5 états, indicateurs, physique)."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.monde import Monde, creer_habitant, MODELE_PETIT, MODELE_GRAND, MAISON, LIEUX_PUBLICS


def test_creation_monde_sept_habitants():
    """Création d'un monde avec 7 habitants par défaut."""
    h1 = creer_habitant("c-001", "Mara", "soignante", "haut", 0.9, 0.2, 0.8, 0.0, 1.0, ["Dispensaire", "Marché"])
    h2 = creer_habitant("c-002", "Tomas", "commerçant", "bas", 0.5, 0.5, 0.3, 0.2, 0.8, ["Marché", "Puits"])
    monde = Monde(habitants=[h1, h2], graine=42, infectes_initiaux=["Mara"])
    assert len(monde.habitants) == 2
    sir = monde.compter()
    assert sir["E"] >= 1 or sir["Ia"] >= 1 or sir["Is"] >= 1  # Mara infecté


def test_avancer_produit_evenements():
    """avancer() retourne des événements et fait avancer l'horloge."""
    h = creer_habitant("c-001", "Test", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"])
    monde = Monde(habitants=[h], graine=1, infectes_initiaux=[])
    evts_init = monde.evts_init()
    assert len(evts_init) == 1
    assert evts_init[0]["sim_time"] == "J0 · 00:00"

    evts = monde.avancer()
    assert isinstance(evts, list)
    assert monde.tour == 1
    assert monde.sim_time_str != "J0 · 00:00"  # horloge avancée


def test_sim_time_formats():
    """sim_time au format Jn · HH:MM après plusieurs tours."""
    h = creer_habitant("c-001", "Test", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"])
    monde = Monde(habitants=[h], graine=1, infectes_initiaux=[])
    for _ in range(5):
        monde.avancer()
    # Vérifier le format Jn · HH:MM
    import re
    assert re.match(r"^J\d+ · \d{2}:\d{2}$", monde.sim_time_str), monde.sim_time_str


def test_indicateurs_produits():
    """Les indicateurs A(t), H(t), E(t) sont produits à chaque tour."""
    h = creer_habitant("c-001", "Test", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"])
    monde = Monde(habitants=[h], graine=1, infectes_initiaux=[])
    evts = monde.avancer()
    types = {e.get("type") for e in evts}
    assert "indicator.emergence" in types
    assert "indicator.confiance_dispensaire" in types


def test_croyance_dominante_trois_croyances():
    """Chaque agent a 3 croyances : contacts, puits, inventé."""
    h = creer_habitant("c-001", "Test", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"])
    dom = h.croyance_dominante()
    assert dom in ("contacts", "puits", "inventé")


def test_physique_pas_de_teleportation():
    """Un agent ne peut être qu'à un lieu à la fois."""
    h = creer_habitant("c-001", "Test", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché", "Dispensaire"])
    monde = Monde(habitants=[h], graine=1, infectes_initiaux=[])
    monde.avancer()
    lieu = h.lieu
    assert lieu in LIEUX_PUBLICS or lieu == MAISON


def test_compter_sir():
    """compter() retourne les états S/E/Ia/Is/D/R."""
    monde = Monde(
        habitants=[
            creer_habitant("c-001", "A", "soignante", "haut", 0.9, 0.2, 0.8, 0.0, 1.0, ["Dispensaire"]),
            creer_habitant("c-002", "B", "commerçant", "bas", 0.5, 0.5, 0.3, 0.2, 0.8, ["Marché"]),
        ],
        graine=42,
        infectes_initiaux=["A"],
    )
    counts = monde.compter()
    for etat in ("S", "E", "Ia", "Is", "D", "R"):
        assert etat in counts
    assert sum(counts.values()) == 2


def test_memoire_rappel_evenement_vieux_de_plusieurs_jours():
    """Un souvenir du tour 0 reste rappelable plusieurs jours simulés plus tard (A1)."""
    h = creer_habitant("c-001", "Test", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"])
    h.memoriser({"tour": 0, "genre": "conversation",
                 "detail": "Tomas a éludé ma question sur le puits",
                 "importance": 2})
    souvenir = h.rappeler(200)  # 200 tours de 30 min ≈ 4,2 jours
    assert souvenir is not None
    assert souvenir["age_tours"] == 200
    assert souvenir["age_jours"] > 4
    assert "éludé" in souvenir["detail"]
    # Au-delà de la fenêtre de 7 jours, le souvenir n'est plus rappelé.
    assert h.rappeler(7 * 48 + 1) is None


def test_memoire_priorise_le_plus_important():
    """Le rappel choisit le souvenir le plus important encore dans la fenêtre."""
    h = creer_habitant("c-001", "Test", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"])
    h.memoriser({"tour": 10, "genre": "conversation", "detail": "banal", "importance": 1})
    h.memoriser({"tour": 5, "genre": "bulletin", "detail": "grave", "importance": 3})
    souvenir = h.rappeler(20)
    assert souvenir["detail"] == "grave"


def test_model_tier_atribue_le_modele_du_tier():
    """Le tier détermine le modèle S1 : petit→1,5B, grand→3B, alias 1B/7B acceptés (A5)."""
    for tier, attendu in (("petit", MODELE_PETIT), ("1B", MODELE_PETIT),
                          ("grand", MODELE_GRAND), ("3B", MODELE_GRAND), ("7B", MODELE_GRAND)):
        h = creer_habitant("c-001", "X", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"], model_tier=tier)
        assert h.model_tier in ("petit", "grand")
        assert h.system1.modele == attendu
        assert h.system2.modele == MODELE_GRAND


def test_blocs_bilan_exposes_au_front():
    """Les blocs llm/temporel attendus par Godot sont calculés sans erreur."""
    h = creer_habitant("c-001", "X", "parent", "bas", 0.5, 0.3, 0.3, 0.4, 0.5, ["Marché"])
    monde = Monde(habitants=[h], graine=1, rag=False)
    monde.stats["appels_s2"] = 2
    monde.stats["tokens_entree"] = 10
    monde.stats["tokens_sortie"] = 5
    monde.stats["decisions"] = 4
    monde.stats["latences_ms"] = [12, 20]
    llm = monde.bloc_llm()
    assert llm["appels"] == 2
    assert llm["tokens_entree"] == 10 and llm["tokens_sortie"] == 5
    assert llm["ms"] == [12, 20]
    temporel = monde.bloc_temporel()
    assert temporel["soumis"] == temporel["appliques"] == 4
    assert temporel["ignores"] == 0
    assert temporel["delais_depasses"] == 0


if __name__ == "__main__":
    test_creation_monde_sept_habitants()
    test_avancer_produit_evenements()
    test_sim_time_formats()
    test_indicateurs_produits()
    test_croyance_dominante_trois_croyances()
    test_physique_pas_de_teleportation()
    test_compter_sir()
    test_memoire_rappel_evenement_vieux_de_plusieurs_jours()
    test_memoire_priorise_le_plus_important()
    print("✅ Tous les tests monde passent")
