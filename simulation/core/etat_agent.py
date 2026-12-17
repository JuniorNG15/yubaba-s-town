"""Machine à états épidémique S → E → Ia/Is → D → R avec phénotypes symptomatiques.

Chaque agent possède un état de santé et un phénotype tiré une seule fois à l'infection
(graine fixe pour reproductibilité). Le phénotype détermine détection, visibilité et
impact comportemental.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import random


class EtatSante(str, Enum):
    SAIN = "S"
    EXPOSE = "E"
    INFECTIEUX_ASYMPTOMATIQUE = "Ia"
    INFECTIEUX_SYMPTOMATIQUE = "Is"
    DETECTE_ISOLE = "D"
    GUERI = "R"


class Phenotype(str, Enum):
    ASYMPTOMATIQUE = "asymptomatique"
    TOUX_FIEVRE = "toux_fievre"
    BOUTONS_ERUPTION = "boutons_eruption"
    GRAVE_DETRESSE = "grave_detresse"


@dataclass
class ProfilInfection:
    """Paramètres tirés une seule fois à l'infection (graine fixe)."""
    incubation_tours: int      # durée E avant passage Ia/Is
    infectiosite_tours: int | float    # math.inf quand la guérison naturelle est désactivée
    delai_detection_tours: int # délai avant détection dispensaire (Is uniquement)
    phenotype: Phenotype
    graine: int

    def est_detectable_par_dispensaire(self) -> bool:
        return self.phenotype in (
            Phenotype.TOUX_FIEVRE,
            Phenotype.BOUTONS_ERUPTION,
            Phenotype.GRAVE_DETRESSE,
        )

    def est_visible_aux_autres(self) -> bool:
        return self.phenotype in (
            Phenotype.TOUX_FIEVRE,
            Phenotype.BOUTONS_ERUPTION,
            Phenotype.GRAVE_DETRESSE,
        )

    def est_grave(self) -> bool:
        return self.phenotype == Phenotype.GRAVE_DETRESSE


@dataclass
class EtatAgent:
    """État santé + phénotype d'un agent."""
    etat: EtatSante = EtatSante.SAIN
    phenotype: Phenotype | None = None
    profil: ProfilInfection | None = None
    tours_dans_etat: int = 0
    detecte: bool = False
    isole: bool = False
    retiré: bool = False  # grave : hospitalisation ou mort

    def peut_contaminer(self) -> bool:
        return self.etat in (EtatSante.INFECTIEUX_ASYMPTOMATIQUE, EtatSante.INFECTIEUX_SYMPTOMATIQUE)

    def est_contagieux(self) -> bool:
        return self.peut_contaminer()

    def infection(
        self,
        phenotype: Phenotype,
        incubation_tours: int,
        infectiosite_tours: int | float,
        delai_detection_tours: int,
        graine: int,
    ) -> None:
        self.etat = EtatSante.EXPOSE
        self.phenotype = phenotype
        self.profil = ProfilInfection(
            incubation_tours=incubation_tours,
            infectiosite_tours=infectiosite_tours,
            delai_detection_tours=delai_detection_tours,
            phenotype=phenotype,
            graine=graine,
        )
        self.tours_dans_etat = 0
        self.detecte = False
        self.isole = False
        self.retiré = False

    def avancer_tour(self, rng: random.Random) -> tuple[EtatSante, bool]:
        """Fait avancer l'état d'un tour. Retourne (nouvel_etat, changement)."""
        avant = self.etat
        changement = False

        if self.etat == EtatSante.SAIN:
            return avant, False

        if self.etat == EtatSante.EXPOSE:
            self.tours_dans_etat += 1
            if self.profil and self.tours_dans_etat >= self.profil.incubation_tours:
                # Passage Ia ou Is selon phénotype
                if self.phenotype == Phenotype.ASYMPTOMATIQUE:
                    self.etat = EtatSante.INFECTIEUX_ASYMPTOMATIQUE
                else:
                    self.etat = EtatSante.INFECTIEUX_SYMPTOMATIQUE
                self.tours_dans_etat = 0
                changement = True
            return self.etat, changement

        if self.etat in (EtatSante.INFECTIEUX_ASYMPTOMATIQUE, EtatSante.INFECTIEUX_SYMPTOMATIQUE):
            self.tours_dans_etat += 1
            if self.profil and self.tours_dans_etat >= self.profil.infectiosite_tours:
                if self.est_grave():
                    self.etat = EtatSante.DETECTE_ISOLE
                    self.retiré = True
                else:
                    self.etat = EtatSante.GUERI
                self.tours_dans_etat = 0
                changement = True
            return self.etat, changement

        if self.etat == EtatSante.DETECTE_ISOLE:
            self.tours_dans_etat += 1
            if self.est_grave():
                # Reste retiré (hospitalisation/mort)
                return self.etat, False
            self.etat = EtatSante.GUERI
            changement = True
            return self.etat, changement

        if self.etat == EtatSante.GUERI:
            return avant, False

        return avant, False

    def est_grave(self) -> bool:
        return self.phenotype == Phenotype.GRAVE_DETRESSE

    def peut_etre_detecte(self) -> bool:
        if self.etat != EtatSante.INFECTIEUX_SYMPTOMATIQUE:
            return False
        if self.profil is None:
            return False
        return self.tours_dans_etat >= self.profil.delai_detection_tours

    def est_visible(self) -> bool:
        if self.phenotype is None or self.profil is None:
            return False
        return self.profil.est_visible_aux_autres()
