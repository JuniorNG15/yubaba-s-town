"""Tests d'intégration — machine à états épidémique (5 états + phénotypes)."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from simulation.core.etat_agent import (
    EtatAgent, EtatSante, Phenotype, ProfilInfection,
)


def test_etat_initial_sain():
    """Un agent commence en état S."""
    e = EtatAgent()
    assert e.etat == EtatSante.SAIN
    assert e.phenotype is None
    assert not e.peut_contaminer()
    assert not e.peut_etre_detecte()


def test_infection_tire_phenotype():
    """L'infection tire un phénotype et des durées (graine fixe)."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.TOUX_FIEVRE,
        incubation_tours=3,
        infectiosite_tours=5,
        delai_detection_tours=2,
        graine=42,
    )
    assert e.etat == EtatSante.EXPOSE
    assert e.phenotype == Phenotype.TOUX_FIEVRE
    assert e.profil is not None
    assert e.profil.incubation_tours == 3
    assert e.profil.infectiosite_tours == 5
    assert e.profil.delai_detection_tours == 2
    assert not e.peut_contaminer()  # E n'est pas encore contagieux


def test_progression_e_vers_ia():
    """E -> Ia après incubation écoulée (asymptomatique)."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.ASYMPTOMATIQUE,
        incubation_tours=2,
        infectiosite_tours=4,
        delai_detection_tours=1,
        graine=1,
    )
    import random
    rng = random.Random(99)
    # Tour 1 : encore E
    etat, changement = e.avancer_tour(rng)
    assert etat == EtatSante.EXPOSE
    assert not changement
    # Tour 2 : passage Ia
    etat, changement = e.avancer_tour(rng)
    assert etat == EtatSante.INFECTIEUX_ASYMPTOMATIQUE
    assert changement
    assert e.peut_contaminer()


def test_progression_is_vers_d():
    """Grave : Is -> D après infectiosité écoulée (détecté/isolé)."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.GRAVE_DETRESSE,
        incubation_tours=1,
        infectiosite_tours=2,
        delai_detection_tours=1,
        graine=1,
    )
    import random
    rng = random.Random(99)
    # Tour 1 : E -> Is (incubation=1)
    etat, _ = e.avancer_tour(rng)
    assert etat == EtatSante.INFECTIEUX_SYMPTOMATIQUE
    # Tour 2 : encore Is (tours_dans_etat=1 < 2)
    etat, _ = e.avancer_tour(rng)
    assert etat == EtatSante.INFECTIEUX_SYMPTOMATIQUE
    # Tour 3 : Is -> D (tours_dans_etat=2 >= 2, phénotype grave)
    etat, changement = e.avancer_tour(rng)
    assert etat == EtatSante.DETECTE_ISOLE
    assert changement
    assert e.est_grave()


def test_progression_is_vers_r_non_grave():
    """Non-grave : Is -> R après infectiosité (guérison, pas de détection forcée)."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.TOUX_FIEVRE,
        incubation_tours=1,
        infectiosite_tours=2,
        delai_detection_tours=1,
        graine=1,
    )
    import random
    rng = random.Random(99)
    etat, _ = e.avancer_tour(rng)  # E -> Is
    assert etat == EtatSante.INFECTIEUX_SYMPTOMATIQUE
    etat, _ = e.avancer_tour(rng)  # Is, tours=1
    assert etat == EtatSante.INFECTIEUX_SYMPTOMATIQUE
    etat, changement = e.avancer_tour(rng)  # Is -> R (tours=2 >= 2)
    assert etat == EtatSante.GUERI
    assert changement


def test_phenotype_asymptomatique_non_detectable():
    """Asymptomatique n'est pas détectable par le dispensaire."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.ASYMPTOMATIQUE,
        incubation_tours=1,
        infectiosite_tours=3,
        delai_detection_tours=1,
        graine=1,
    )
    assert not e.profil.est_detectable_par_dispensaire()
    assert not e.profil.est_visible_aux_autres()


def test_phenotype_toux_detectable():
    """Toux/fièvre est détectable et visible."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.TOUX_FIEVRE,
        incubation_tours=1,
        infectiosite_tours=3,
        delai_detection_tours=1,
        graine=1,
    )
    assert e.profil.est_detectable_par_dispensaire()
    assert e.profil.est_visible_aux_autres()


def test_phenotype_boutons_visible():
    """Boutons/éruption est très visible."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.BOUTONS_ERUPTION,
        incubation_tours=1,
        infectiosite_tours=3,
        delai_detection_tours=1,
        graine=1,
    )
    assert e.profil.est_visible_aux_autres()


def test_phenotype_grave_retire():
    """Grave -> retiré (hospitalisation/mort)."""
    e = EtatAgent()
    e.infection(
        phenotype=Phenotype.GRAVE_DETRESSE,
        incubation_tours=1,
        infectiosite_tours=2,
        delai_detection_tours=1,
        graine=1,
    )
    assert e.profil.est_grave()


def test_reprodubilite_graine():
    """Même graine = mêmes paramètres d'infection."""
    e1 = EtatAgent()
    e1.infection(Phenotype.ASYMPTOMATIQUE, 2, 3, 1, graine=42)
    e2 = EtatAgent()
    e2.infection(Phenotype.ASYMPTOMATIQUE, 2, 3, 1, graine=42)
    assert e1.profil.incubation_tours == e2.profil.incubation_tours
    assert e1.profil.infectiosite_tours == e2.profil.infectiosite_tours


if __name__ == "__main__":
    test_etat_initial_sain()
    test_infection_tire_phenotype()
    test_progression_e_vers_ia()
    test_progression_is_vers_d()
    test_phenotype_asymptomatique_non_detectable()
    test_phenotype_toux_detectable()
    test_phenotype_boutons_visible()
    test_phenotype_grave_retire()
    test_reprodubilite_graine()
    print("✅ Tous les tests etat_agent passent")
