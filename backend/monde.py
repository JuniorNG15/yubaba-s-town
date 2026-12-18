"""Cœur de simulation — monde épidémique à double sens.

États : S → E → Ia/Is → D → R avec phénotypes symptomatiques.
sim_time au format « J3 · 14:00 ».
Règles physiques : pas de téléportation, portée de perception par rôle.
"""

from __future__ import annotations

import copy
import math
import os
import random
from dataclasses import dataclass, field
from typing import Any

from simulation.core.etat_agent import (
    EtatAgent,
    EtatSante,
    Phenotype,
    ProfilInfection,
)
from simulation.core.horloge import SimTime
from simulation.agents.router import (
    ContexteDecision,
    MotifEscalade,
    NiveauDecision,
    RouteurDecision,
)
from simulation.agents.system1 import ActionS1, Systeme1
from simulation.agents.system2 import DecisionS2, Systeme2
from simulation.agents.conversation import generer_echange, generer_echange_local
from platform.kafka.sujets import SUJETS, nom_sujet
from simulation.core.sobriete import CarbonTrackerRun, demarrer_metrics, get_metrics
from simulation.agents.rag_vectoriel import VectorRAG, MemoireCollective
from backend.llm import embedding

MAISON = "Maison"
LIEUX_PUBLICS = ["Marché", "École", "Atelier", "Dispensaire", "Puits"]

# Coordonnées statiques des lieux (pour règles physiques de proximité)
LIEUX_POSITIONS = {
    "Marché": (0, 0, "centre"),
    "École": (-40, 0, "centre"),
    "Atelier": (40, 0, "centre"),
    "Dispensaire": (0, 60, "peripherie"),
    "Puits": (0, -60, "peripherie"),
    "Maison": None,  # chaque agent a sa propre maison
}

# Portée de perception physique (mètres) — identique pour tous les agents
PORTEE_PHYSIQUE = 50

# Endpoint HTTP du service Laya (routeur décisionnel S1/S2).
LAYA_URL_DEFAUT = "http://localhost:8081/decider"


@dataclass
class Habitant:
    id: str
    nom: str
    role: str
    quartier: str
    confiance: float  # envers le dispensaire (0-1)
    croyance_puits: float
    croyance_contact: float
    croyance_invente: float
    seuil: float
    habituels: list[str]
    budget_appels_s2: int  # appels S2 par jour simulé
    model_tier: str  # "petit" ou "grand"

    # État dynamique
    etat: EtatAgent = field(default_factory=EtatAgent)
    position: tuple[float, float] = (0.0, 0.0)
    zone: str = "centre"
    lieu: str = MAISON
    memoire: list[dict] = field(default_factory=list)
    historique_decisions: list[dict] = field(default_factory=list)

    # Composants IA
    system1: Systeme1 | None = None
    system2: Systeme2 | None = None
    routeur: RouteurDecision | None = None
    derniere_routeur_trace: dict = field(default_factory=dict)
    dernier_souvenir: dict | None = None

    def portee(self) -> float:
        return PORTEE_PHYSIQUE

    def croyance_dominante(self) -> str:
        """Retourne la croyance dominante : contacts, puits ou inventé."""
        valeurs = {
            "contacts": self.croyance_contact,
            "puits": self.croyance_puits,
            "inventé": self.croyance_invente,
        }
        return max(valeurs, key=valeurs.get)

    def croyances(self) -> dict[str, float]:
        return {
            "contacts": self.croyance_contact,
            "puits": self.croyance_puits,
            "inventé": self.croyance_invente,
        }

    def ajuster_croyance(self, cible: str, delta: float) -> float:
        """Ajuste une croyance (bornée 0–1) et retourne sa nouvelle valeur."""
        attributs = {
            "contacts": "croyance_contact",
            "puits": "croyance_puits",
            "inventé": "croyance_invente",
        }
        attribut = attributs.get(cible)
        if attribut is None:
            return 0.0
        nouvelle = max(0.0, min(1.0, getattr(self, attribut) + delta))
        setattr(self, attribut, nouvelle)
        return nouvelle

    def memoriser(self, entree: dict, limite: int = 100) -> None:
        """Ajoute un souvenir, en gardant les plus importants et les plus récents."""
        self.memoire.append(entree)
        if len(self.memoire) > limite:
            self.memoire.sort(
                key=lambda m: (m.get("importance", 1), m.get("tour", 0)),
                reverse=True,
            )
            del self.memoire[limite:]

    def rappeler(self, tour_actuel: int, fenetre_tours: int = 7 * 48) -> dict | None:
        """Rappelle le souvenir le plus saillant encore dans la fenêtre (7 jours simulés).

        Chaque tour dure 30 minutes : 48 tours = 1 jour simulé. L'âge est exposé
        en tours et en jours pour que la décision puisse en tenir compte.
        """
        if not self.memoire:
            return None
        recents = [
            m for m in self.memoire
            if 0 <= tour_actuel - m.get("tour", 0) <= fenetre_tours
        ]
        if not recents:
            return None
        m = max(recents, key=lambda x: (x.get("importance", 1), x.get("tour", 0)))
        age = tour_actuel - m.get("tour", 0)
        return {**m, "age_tours": age, "age_jours": round(age / 48.0, 2)}

    def peut_voir(self, autre: "Habitant") -> bool:
        """Règle physique : un agent ne voit que dans son rayon de perception."""
        if self.position == (0.0, 0.0) and autre.position == (0.0, 0.0):
            return True  # non initialisé, on autorise
        dx = self.position[0] - autre.position[0]
        dy = self.position[1] - autre.position[1]
        distance = math.hypot(dx, dy)
        return distance <= self.portee()


MODELE_PETIT = "qwen2.5:1.5b-instruct"
MODELE_GRAND = "qwen2.5:3b-instruct"


def normaliser_tier(model_tier: str) -> str:
    """Ramène les libellés de taille (1,5B/3B, anciens 1B/7B) aux tiers."""
    tier = (model_tier or "").strip().casefold()
    if "3b" in tier or "7b" in tier or tier in ("grand", "gros", "grand (3b)"):
        return "grand"
    return "petit"


def modele_du_tier(model_tier: str) -> str:
    return MODELE_GRAND if normaliser_tier(model_tier) == "grand" else MODELE_PETIT


def creer_habitant(
    identifiant: str,
    nom: str,
    role: str,
    quartier: str,
    confiance: float,
    croyance_puits: float,
    croyance_contact: float,
    croyance_invente: float,
    seuil: float,
    habituels: list[str],
    budget_appels_s2: int = 5,
    model_tier: str = "petit",
    position: tuple[float, float] = (0.0, 0.0),
    zone: str = "centre",
    llm_client=None,
    laya_url: str | None = None,
    decision: str | None = None,
    archi: str = "routeur",
) -> Habitant:
    h = Habitant(
        id=identifiant,
        nom=nom,
        role=role,
        quartier=quartier,
        confiance=confiance,
        croyance_puits=croyance_puits,
        croyance_contact=croyance_contact,
        croyance_invente=croyance_invente,
        seuil=seuil,
        habituels=list(habituels),
        budget_appels_s2=budget_appels_s2,
        model_tier=model_tier,
        position=position,
        zone=zone,
    )
    # Décision par agent : "regles", un identifiant de modèle, ou None pour
    # conserver le comportement historique piloté par ``model_tier``.
    # ``decision`` prime sur le tier et permet d'honorer les affectations par
    # habitant envoyées par le tableau de bord.
    h.strategie_agent = decision or "historique"
    h.regles_only = decision == "regles"
    if decision in (MODELE_PETIT, MODELE_GRAND):
        tier = normaliser_tier(MODELE_GRAND if decision == MODELE_GRAND else "petit")
    else:
        tier = normaliser_tier(model_tier)
    h.model_tier = tier
    modele_s1 = modele_du_tier(tier)
    modele_s2 = MODELE_GRAND
    h.system1 = Systeme1(modele=modele_s1, llm_client=llm_client)
    h.system2 = Systeme2(modele=modele_s2, llm_client=llm_client)
    h.archi = archi
    # Le routeur n'est consulté que si l'agent peut utiliser un modèle et que
    # l'architecture choisie est « routeur ». En « unique » ou en règles, Laya
    # n'est jamais appelé.
    if h.regles_only or archi == "unique":
        h.routeur = None
    else:
        h.routeur = RouteurDecision(
            laya_url=laya_url or os.environ.get("LAYA_URL", LAYA_URL_DEFAUT)
        )
    return h


class Monde:
    """Moteur de simulation principal."""

    def __init__(
        self,
        habitants: list[Habitant],
        beta: float = 0.15,
        gamma: float = 0.1,
        graine: int = 42,
        delai_bulletin: int = 2,
        infectes_initiaux: list[str] | None = None,
        llm_client=None,
        conversation_active: bool = False,
        modele_conversation: str = "qwen2.5:1.5b-instruct",
        temperature_conversation: float = 0.7,
        conversations_max_par_tour: int | None = None,
        mode_conversation: str = "llm",
        store=None,
        run_id: str | None = None,
        rag: bool = True,
        archi: str = "routeur",
        mode: str = "synchrone",
        politique: str | dict | None = None,
    ):
        self.rng = random.Random(graine)
        self.beta = beta
        self.gamma = gamma
        self.delai_bulletin = delai_bulletin
        self.tour = 0
        self.sim_time_str = "J0 · 00:00"
        self.habitants = {h.id: h for h in habitants}
        self.ordre_habitants = [h.id for h in habitants]
        self.historique_infectes: list[int] = []
        self.dernier_bulletin = 0
        self.lieux_fermes: set[str] = set()
        self.evenements: list[dict] = []
        self.llm_client = llm_client
        self.conversation_active = conversation_active
        self.modele_conversation = modele_conversation
        self.temperature_conversation = temperature_conversation
        self.conversations_max_par_tour = conversations_max_par_tour
        self.mode_conversation = mode_conversation
        self.store = store
        self.run_id = run_id
        self.archi = archi
        self.mode = mode
        self.politique = politique
        self.injections: list[dict] = []
        # Le RAG vectoriel n'est ouvert que s'il est demandé ET qu'un store
        # pgvector est disponible ; sinon on reste en repli mémoire/statique.
        self.rag = VectorRAG(store) if (store is not None and rag) else None
        self.memoire_collective = MemoireCollective(store) if store is not None else None
        self.stats = {
            "appels_s1": 0,
            "appels_s2": 0,
            "replis_s2": 0,
            "appels_laya": 0,
            "replis_laya": 0,
            "tokens_entree": 0,
            "tokens_sortie": 0,
            "appels_conversation": 0,
            "replis_conversation": 0,
            "tokens_conversation_entree": 0,
            "tokens_conversation_sortie": 0,
            "decisions": 0,
            "latences_ms": [],
        }

        # Initialisation états
        for h in self.habitants.values():
            h.etat = EtatAgent(etat=EtatSante.SAIN)

        if infectes_initiaux:
            selection = [h for h in self.habitants.values() if h.nom in infectes_initiaux]
        else:
            selection = [self.rng.choice(list(self.habitants.values()))] if self.habitants else []

        for h in selection:
            self.infecter_agent(h, graine)

        self.historique_infectes = [len(selection)]

    def _sim_time(self) -> str:
        return self.sim_time_str

    def _avancer_horloge(self) -> None:
        """Avance l'horloge simulée de 30 minutes par tour."""
        st = SimTime.parse(self.sim_time_str)
        total = st.to_minutes() + 30
        self.sim_time_str = str(SimTime.from_minutes(total))
        self.tour += 1

    def infecter_agent(self, h: Habitant, graine: int) -> None:
        """Infecte un agent avec un phénotype tiré à la graine fixe."""
        rng_infection = random.Random(graine + hash(h.id) % 10000)
        phenotype = rng_infection.choice(list(Phenotype))
        incubation = rng_infection.randint(2, 5)
        infectiosite = rng_infection.randint(3, 7)
        delai_det = rng_injection = rng_infection.randint(1, 3)
        h.etat.infection(
            phenotype=phenotype,
            incubation_tours=incubation,
            infectiosite_tours=infectiosite,
            delai_detection_tours=delai_det,
            graine=graine,
        )

    def evts_init(self) -> list[dict]:
        evts = []
        for h in self.habitants.values():
            evts.append({
                "tour": 0,
                "habitant": h.nom,
                "agent_id": h.id,
                "type": "init",
                "lieu": h.lieu,
                "etat": h.etat.etat.value,
                "role": h.role,
                "quartier": h.quartier,
                "confiance": h.confiance,
                "croyance_puits": h.croyance_puits,
                "croyance_contact": h.croyance_contact,
                "croyance_invente": h.croyance_invente,
                "strategie_agent": getattr(h, "strategie_agent", "historique"),
                "modele_prevu": h.model_tier,
                "position": list(h.position),
                "zone": h.zone,
                "sim_time": self._sim_time(),
            })
        return evts

    def _decisions(self, T: int, evts: list[dict], risque: float) -> None:
        """Phase de décision : chaque agent choisit son prochain lieu."""
        for rang, h_id in enumerate(self.ordre_habitants):
            h = self.habitants[h_id]
            h.derniere_routeur_trace = {}
            h.dernier_souvenir = None
            # Mode asynchrone approximé : chaque agent ne révise sa décision
            # qu'à sa propre cadence (décalée par son rang), au lieu de tous
            # les tours. Le scheduler complet reste disponible séparément.
            if self.mode == "asynchrone" and (T + rang) % (1 + rang % 3) != 0:
                continue
            if h.etat.etat == EtatSante.DETECTE_ISOLE and h.etat.est_grave():
                # Agent grave : retiré, pas de décision
                continue
            if h.etat.etat == EtatSante.DETECTE_ISOLE:
                choix = MAISON
                regle = "R_isolement"
                detail = "détecté, isolement"
            else:
                choix, regle, detail = self._decider_agent(h, T, risque)
            h.decision = {
                "tour": T,
                "choix": choix,
                "regle": regle,
                "detail": detail,
                "risque_percu": h.etat.etat.value,
                "niveau_ia": "S1" if regle.startswith("S1") else "S2",
                "routeur_source": h.derniere_routeur_trace.get("source"),
                "p_escalade": h.derniere_routeur_trace.get("p_escalade_oui"),
                "croyance_dominante": h.croyance_dominante(),
                "seuil": h.seuil,
                "croyances": {
                    "contacts": h.croyance_contact,
                    "puits": h.croyance_puits,
                    "inventé": h.croyance_invente,
                },
                "memoire_active": bool(h.dernier_souvenir),
                "memoire_age_jours": h.dernier_souvenir["age_jours"]
                if h.dernier_souvenir else None,
                "memoire_genre": h.dernier_souvenir.get("genre")
                if h.dernier_souvenir else None,
            }
            h.historique_decisions.append(dict(h.decision))
            self.stats["decisions"] += 1
            evts.append({
                "tour": T,
                "habitant": h.nom,
                "agent_id": h.id,
                "type": "decision",
                "choix": choix,
                "regle": regle,
                "detail": detail,
                "strategie_agent": getattr(h, "strategie_agent", "historique"),
                "modele_prevu": h.model_tier,
                "routeur_source": h.derniere_routeur_trace.get("source"),
                "p_escalade": h.derniere_routeur_trace.get("p_escalade_oui"),
                "croyance_dominante": h.croyance_dominante(),
                "seuil": h.seuil,
                "croyances": {
                    "contacts": h.croyance_contact,
                    "puits": h.croyance_puits,
                    "inventé": h.croyance_invente,
                },
                "memoire_active": bool(h.dernier_souvenir),
                "memoire_age_jours": h.dernier_souvenir["age_jours"]
                if h.dernier_souvenir else None,
                "memoire_genre": h.dernier_souvenir.get("genre")
                if h.dernier_souvenir else None,
                "sim_time": self._sim_time(),
            })
            if choix != h.lieu:
                evts.append({
                    "tour": T,
                    "habitant": h.nom,
                    "agent_id": h.id,
                    "type": "deplacement",
                    "de": h.lieu,
                    "vers": choix,
                    "sim_time": self._sim_time(),
                })
                h.lieu = choix
                # Mise à jour position selon le nouveau lieu
                pos = LIEUX_POSITIONS.get(choix)
                if pos:
                    h.position = (pos[0], pos[1])
                    h.zone = pos[2]

    def _decider_agent(self, h: Habitant, T: int, risque: float) -> tuple[str, str, str]:
        """Décision d'un agent via le routeur double-processus."""
        # Contexte pour le routeur
        perception = ""
        for autre_id, autre in self.habitants.items():
            if autre_id == h.id:
                continue
            if autre.etat.etat in (EtatSante.INFECTIEUX_SYMPTOMATIQUE, EtatSante.INFECTIEUX_ASYMPTOMATIQUE):
                if h.peut_voir(autre):
                    perception = f"{autre.nom} semble malade à {autre.lieu}"
                    break

        bulletin = None
        if self.dernier_bulletin > 0:
            bulletin = f"{self.dernier_bulletin} cas déclarés"

        croyances = {
            "contacts": h.croyance_contact,
            "puits": h.croyance_puits,
            "inventé": h.croyance_invente,
        }
        souvenir = h.rappeler(T)
        memoire_txt = ""
        if souvenir:
            memoire_txt = (
                f"Il y a {souvenir['age_jours']:.1f} jour(s) : {souvenir['detail']}"
            )
        h.dernier_souvenir = souvenir
        ctx = ContexteDecision(
            agent_id=h.id,
            role=h.role,
            sim_time=self._sim_time(),
            position={"x": h.position[0], "y": h.position[1], "zone": h.zone},
            perception=perception,
            bulletin_dispensaire=bulletin,
            confiance_dispensaire=h.confiance,
            budget_s2_restant=h.budget_appels_s2,
            etat_sante=h.etat.etat.value,
            plan_actuel=f"aller à {h.lieu}",
            croyances=croyances,
            seuil_escalade=h.seuil,
            memoire=memoire_txt,
        )

        if getattr(h, "regles_only", False):
            # Règles pures : réflexe S1 uniquement, ni routeur ni LLM.
            self.stats["appels_s1"] += 1
            if h.system1:
                action = h.system1.action_par_defaut(h.role, h.lieu, h.habituels)
                return action.cible, "S1_reflexe", action.raison
            lieux = [l for l in h.habituels if l not in self.lieux_fermes] or [MAISON]
            return self.rng.choice(lieux), "S1_defaut", "déplacement par défaut"

        if getattr(h, "archi", "routeur") == "unique":
            # Architecture « unique » : pas de routeur, on va directement en S2.
            h.derniere_routeur_trace = {"source": "unique", "niveau": "S2"}
            niveau = NiveauDecision.S2
        else:
            sortie = h.routeur.evaluer(ctx) if h.routeur else None
            h.derniere_routeur_trace = dict(sortie.trace) if sortie else {}
            if h.derniere_routeur_trace.get("source") == "laya":
                self.stats["appels_laya"] += 1
            elif h.derniere_routeur_trace:
                self.stats["replis_laya"] += 1
            niveau = sortie.niveau if sortie else None

        if niveau == NiveauDecision.S2 and h.system2:
            # Délibératif S2
            options = list(h.habituels) + [MAISON]
            lieux_ouverts = [l for l in options if l not in self.lieux_fermes]
            if not lieux_ouverts:
                lieux_ouverts = [MAISON]
            dominante = h.croyance_dominante()
            croyances_txt = (
                f"contacts={croyances['contacts']:.2f}, puits={croyances['puits']:.2f}, "
                f"inventé={croyances['inventé']:.2f} (dominante : {dominante})"
            )
            # RAG : connaissances pertinentes injectées dans la délibération S2.
            contexte_rag = ""
            if self.rag is not None:
                query_rag = (
                    f"{h.role} {perception} {bulletin or ''} "
                    f"croyance dominante {dominante} maladie fièvre grise puits contacts"
                )
                try:
                    vecteur = embedding(query_rag)
                    docs = self.rag.recuperer(vecteur, agent_id=h.id, k=3)
                    contexte_rag = self.rag.formater_pour_prompt(docs)
                except Exception:
                    contexte_rag = ""
            dec = h.system2.decidor(
                contexte=(
                    f"Role: {h.role}, Etat: {h.etat.etat.value}, "
                    f"Phénotype: {h.etat.phenotype.value if h.etat.phenotype else 'aucun'}, "
                    f"Croyances: {croyances_txt}, Seuil d'escalade personnel: {h.seuil:.2f}"
                    + (f", Souvenir: {memoire_txt}" if memoire_txt else "")
                    + (f"\nConnaissances (RAG):\n{contexte_rag}" if contexte_rag else "")
                ),
                question=f"Où aller au tour {T} ? Risque perçu : {risque:.2f}. {perception}",
                options=lieux_ouverts,
            )
            if dec:
                self.stats["appels_s2"] += 1
                self.stats["tokens_entree"] += dec.metadonnees.get("tokens_entree", 0) if dec.metadonnees else 0
                self.stats["tokens_sortie"] += dec.metadonnees.get("tokens_sortie", 0) if dec.metadonnees else 0
                latence = dec.metadonnees.get("ms") if dec.metadonnees else None
                if isinstance(latence, (int, float)):
                    self.stats["latences_ms"].append(latence)
                h.budget_appels_s2 = h.routeur.consommer_budget(h.budget_appels_s2) if h.routeur else h.budget_appels_s2
                return dec.choix, "S2_delibere", dec.raison
            # Fallback si S2 échoue
            self.stats["replis_s2"] += 1

        # S1 réflexe
        self.stats["appels_s1"] += 1
        if h.system1:
            action = h.system1.action_par_defaut(h.role, h.lieu, h.habituels)
            return action.cible, "S1_reflexe", action.raison
        # Par défaut sans IA
        lieux = [l for l in h.habituels if l not in self.lieux_fermes] or [MAISON]
        return self.rng.choice(lieux), "S1_defaut", "déplacement par défaut"

    def _contacts(self, T: int, evts: list[dict]) -> list[dict]:
        """Détecte les co-présences dans les lieux publics (règle physique : même lieu)."""
        contacts = []
        par_lieu: dict[str, list[Habitant]] = {}
        for h in self.habitants.values():
            if h.lieu != MAISON and h.lieu not in self.lieux_fermes:
                par_lieu.setdefault(h.lieu, []).append(h)

        for lieu, groupe in par_lieu.items():
            for i, a in enumerate(groupe):
                for b in groupe[i + 1:]:
                    # Règle physique : pas de téléportation, même lieu requis
                    contact = {
                        "tour": T,
                        "type": "contact",
                        "habitant": a.nom,
                        "agent_id": a.id,
                        "avec": b.nom,
                        "avec_id": b.id,
                        "lieu": lieu,
                        "sim_time": self._sim_time(),
                    }
                    contacts.append(contact)
        evts.extend(contacts)
        return contacts

    def _profil_conversation(self, h: Habitant) -> dict:
        return {
            "nom": h.nom,
            "role": h.role,
            "croyances": {
                "contacts": h.croyance_contact,
                "puits": h.croyance_puits,
                "inventé": h.croyance_invente,
            },
        }

    def _conversations(self, T: int, evts: list[dict], contacts: list[dict]) -> None:
        """Un échange libre par paire coprésente et par tour (sans plafond global)."""
        if not self.conversation_active:
            return
        deja_vus: set[tuple[str, str]] = set()
        faits = 0
        for contact in contacts:
            if (self.conversations_max_par_tour is not None
                    and faits >= self.conversations_max_par_tour):
                break
            a = self.habitants[contact["agent_id"]]
            b = self.habitants[contact["avec_id"]]
            cle = tuple(sorted((a.id, b.id)))
            if cle in deja_vus:
                continue
            deja_vus.add(cle)
            faits += 1
            self.stats["appels_conversation"] += 1
            if self.mode_conversation == "local" or self.llm_client is None:
                echange = generer_echange_local(
                    self._profil_conversation(a),
                    self._profil_conversation(b),
                    contact["lieu"],
                )
            else:
                echange = generer_echange(
                    self.llm_client,
                    locuteur=self._profil_conversation(a),
                    auditeur=self._profil_conversation(b),
                    lieu=contact["lieu"],
                    modele=self.modele_conversation,
                    temperature=self.temperature_conversation,
                )
            if echange is None:
                # Repli local : un échange doit toujours être affiché au front.
                self.stats["replis_conversation"] += 1
                echange = generer_echange_local(
                    self._profil_conversation(a),
                    self._profil_conversation(b),
                    contact["lieu"],
                )
            metriques = echange.get("metadonnees") or {}
            self.stats["tokens_conversation_entree"] += metriques.get("tokens_entree", 0)
            self.stats["tokens_conversation_sortie"] += metriques.get("tokens_sortie", 0)
            latence = metriques.get("ms")
            if isinstance(latence, (int, float)):
                self.stats["latences_ms"].append(latence)
            evts.append({
                "tour": T,
                "type": "agent.conversation",
                "habitant": a.nom,
                "agent_id": a.id,
                "avec": b.nom,
                "avec_id": b.id,
                "lieu": contact["lieu"],
                "texte": echange["texte"],
                "reponse": echange["reponse"],
                "modele": self.modele_conversation,
                "sim_time": self._sim_time(),
            })
            # Mémoire propre de chaque participant (A1) : ce qui a été dit et entendu.
            a.memoriser({
                "tour": T,
                "genre": "conversation",
                "avec": b.nom,
                "lieu": contact["lieu"],
                "detail": f"{a.nom} a dit à {b.nom} : « {echange['texte']} »",
                "importance": 2,
            })
            b.memoriser({
                "tour": T,
                "genre": "conversation",
                "avec": a.nom,
                "lieu": contact["lieu"],
                "detail": f"{a.nom} lui a dit : « {echange['texte']} »",
                "importance": 2,
            })
            for participant, autre in ((a, b), (b, a)):
                evts.append({
                    "tour": T,
                    "type": "souvenir",
                    "habitant": participant.nom,
                    "agent_id": participant.id,
                    "genre": "conversation",
                    "avec": autre.nom,
                    "lieu": contact["lieu"],
                    "detail": participant.memoire[-1]["detail"],
                    "sim_time": self._sim_time(),
                })
            # A2 : l'échange modifie ce que le destinataire croit (puis décide).
            cible = a.croyance_dominante()
            avant = b.croyances()[cible]
            influence = 0.15 * (1.0 - avant) * max(0.2, a.confiance)
            nouvelle = b.ajuster_croyance(cible, influence)
            if abs(nouvelle - avant) > 1e-9:
                evts.append({
                    "tour": T,
                    "type": "agent.belief.changed",
                    "habitant": b.nom,
                    "agent_id": b.id,
                    "cible": cible,
                    "valeur": nouvelle,
                    "source": "conversation",
                    "avec_id": a.id,
                    "sim_time": self._sim_time(),
                })

    def _sante(self, T: int, evts: list[dict]) -> None:
        """Transmission + progression des états (S→E→Ia/Is→D→R)."""
        contacts = self._contacts(T, evts)
        self._conversations(T, evts, contacts)
        par_id = {h.id: h for h in self.habitants.values()}
        sources: dict[str, list[Habitant]] = {}

        for contact in contacts:
            a = par_id[contact["agent_id"]]
            b = par_id[contact["avec_id"]]
            for cible, source in ((a, b), (b, a)):
                if cible.etat.etat == EtatSante.SAIN and source.etat.peut_contaminer():
                    sources.setdefault(cible.id, []).append(source)

        nouveaux_infectes: list[tuple[Habitant, Habitant]] = []
        for h in self.habitants.values():
            exposés = sources.get(h.id, [])
            if exposés:
                tirage = self.rng.random()
                if tirage < 1 - (1 - self.beta) ** len(exposés):
                    cumul = 0.0
                    for source in exposés:
                        cumul += self.beta * (1 - self.beta) ** exposés.index(source)
                        if tirage < cumul:
                            break
                    nouveaux_infectes.append((h, source))

        # Progression des états existants
        for h in self.habitants.values():
            if h.etat.etat != EtatSante.SAIN:
                ancien = h.etat.etat
                nouvel, changement = h.etat.avancer_tour(self.rng)
                if changement:
                    evts.append({
                        "tour": T,
                        "habitant": h.nom,
                        "agent_id": h.id,
                        "type": "agent.health.changed",
                        "previous_state": ancien.value,
                        "new_state": nouvel.value,
                        "phenotype": h.etat.phenotype.value if h.etat.phenotype else None,
                        "visible": h.etat.est_visible(),
                        "detectable_by_dispensary": h.etat.profil.est_detectable_par_dispensaire() if h.etat.profil else False,
                        "sim_time": self._sim_time(),
                    })

                    # Événement symptôme si passage symptomatique
                    if nouvel == EtatSante.INFECTIEUX_SYMPTOMATIQUE and h.etat.phenotype:
                        evts.append({
                            "tour": T,
                            "habitant": h.nom,
                            "agent_id": h.id,
                            "type": "agent.symptom.changed",
                            "previous_state": ancien.value,
                            "new_state": nouvel.value,
                            "symptome": h.etat.phenotype.value,
                            "visible": h.etat.est_visible(),
                            "detectable_by_dispensary": h.etat.profil.est_detectable_par_dispensaire() if h.etat.profil else False,
                            "sim_time": self._sim_time(),
                        })

                    # Détection dispensaire
                    if h.etat.peut_etre_detecte() and not h.etat.detecte:
                        h.etat.detecte = True
                        h.etat.isole = True
                        evts.append({
                            "tour": T,
                            "habitant": h.nom,
                            "agent_id": h.id,
                            "type": "agent.health.changed",
                            "previous_state": nouvel.value,
                            "new_state": EtatSante.DETECTE_ISOLE.value,
                            "phenotype": h.etat.phenotype.value if h.etat.phenotype else None,
                            "visible": True,
                            "detectable_by_dispensary": True,
                            "sim_time": self._sim_time(),
                        })

        # Nouvelles infections
        for h, source in nouveaux_infectes:
            self.infecter_agent(h, self.rng.randint(0, 100000))
            h.etat.etat = EtatSante.INFECTIEUX_ASYMPTOMATIQUE
            # Phénotype déjà tiré dans infecter_agent, on force Ia
            h.etat.phenotype = Phenotype.ASYMPTOMATIQUE  # sera corrigé par infection() si besoin
            # Re-tirer le phénotype correctement
            # (l'infection ci-dessus a déjà tiré un phénotype, on garde l'état Ia)
            evts.append({
                "tour": T,
                "habitant": h.nom,
                "agent_id": h.id,
                "type": "contact.transmission",
                "source": source.nom,
                "source_id": source.id,
                "lieu": h.lieu,
                "sim_time": self._sim_time(),
            })

        # Guérisons déjà gérées dans avancer_tour
        for h in self.habitants.values():
            if h.etat.etat == EtatSante.GUERI:
                pass  # déjà émis par avancer_tour

    def _information_officielle(self, T: int, evts: list[dict]) -> None:
        """Bulletin du dispensaire avec retard."""
        bulletin = self._bulletin()
        nouveau = bulletin != self.dernier_bulletin
        self.dernier_bulletin = bulletin

        if bulletin > 0:
            evts.append({
                "tour": T,
                "habitant": "Dispensaire",
                "agent_id": "dispensaire",
                "type": "dispensary.bulletin",
                "cas": bulletin,
                "date_observation": max(0, self.tour - self.delai_bulletin),
                "sim_time": self._sim_time(),
            })
            for h in self.habitants.values():
                # Le bulletin renforce la croyance "contacts" selon la confiance
                mouvement = 0.1 * h.confiance * (1 - h.croyance_contact)
                h.croyance_contact = min(1.0, h.croyance_contact + mouvement)
                if nouveau:
                    h.memoriser({
                        "tour": T,
                        "genre": "bulletin",
                        "detail": f"le dispensaire déclare {bulletin} cas",
                        "importance": 2,
                    })
                    evts.append({
                        "tour": T,
                        "habitant": h.nom,
                        "agent_id": h.id,
                        "type": "souvenir",
                        "genre": "bulletin",
                        "detail": h.memoire[-1]["detail"],
                        "sim_time": self._sim_time(),
                    })
                    evts.append({
                        "tour": T,
                        "habitant": h.nom,
                        "agent_id": h.id,
                        "type": "agent.belief.changed",
                        "cible": "contacts",
                        "valeur": h.croyance_contact,
                        "sim_time": self._sim_time(),
                    })

    def _bulletin(self) -> int:
        i = self.tour - self.delai_bulletin
        return self.historique_infectes[i] if i >= 0 and i < len(self.historique_infectes) else 0

    def _calculer_indicateurs(self, T: int, evts: list[dict]) -> None:
        """Calcule A(t), H(t), E(t) et confiance dispensaire."""
        total = len(self.habitants)
        if total == 0:
            return

        croyances = {"contacts": 0, "puits": 0, "inventé": 0}
        confiance_somme = 0.0
        for h in self.habitants.values():
            dom = h.croyance_dominante()
            croyances[dom] += 1
            confiance_somme += h.confiance

        proportions = {k: v / total for k, v in croyances.items()}
        # Entropie H(t)
        H = 0.0
        import math as _m
        for p in proportions.values():
            if p > 0:
                H -= p * _m.log(p)
        K = 3
        E = 1.0 - H / _m.log(K) if K > 1 else 0.0
        confiance_moyenne = confiance_somme / total
        rumeur = sum(1 for h in self.habitants.values()
                     if h.croyance_puits >= 0.5) / total
        comportement = sum(1 for h in self.habitants.values()
                           if h.lieu == MAISON) / total
        comptes = self.compter()
        sain = comptes[EtatSante.SAIN.value]
        infectieux = (comptes[EtatSante.INFECTIEUX_ASYMPTOMATIQUE.value]
                      + comptes[EtatSante.INFECTIEUX_SYMPTOMATIQUE.value])
        retablis = comptes[EtatSante.GUERI.value]

        evts.append({
            "tour": T,
            "habitant": "Monde",
            "agent_id": "monde",
            "type": "indicator.emergence",
            "A_contacts": proportions["contacts"],
            "A_puits": proportions["puits"],
            "A_invente": proportions["inventé"],
            "H": H,
            "E": E,
            "confiance": confiance_moyenne,
            "rumeur": rumeur,
            "comportement": comportement,
            "contagion": infectieux,
            "cumul": infectieux + retablis,
            "S": sain,
            "I": infectieux,
            "R": retablis,
            "sim_time": self._sim_time(),
        })
        evts.append({
            "tour": T,
            "habitant": "Monde",
            "agent_id": "monde",
            "type": "indicator.confiance_dispensaire",
            "valeur": confiance_moyenne,
            "sim_time": self._sim_time(),
        })

    def injecter(self, contenu: str, cible: str = "tous", valeur=None,
                 source: str = "api") -> dict:
        """Programme une injection (rumeur, événement) appliquée au tour suivant."""
        if not isinstance(contenu, str) or not contenu.strip():
            raise ValueError("contenu d'injection vide")
        injection = {
            "id": f"inj-{self.tour + 1:04d}-{len(self.injections) + 1}",
            "tour": self.tour + 1,
            "source": str(source),
            "cible": str(cible or "tous"),
            "contenu": contenu.strip(),
            "valeur": valeur,
        }
        self.injections.append(injection)
        return injection

    def _cibles_injection(self, cible: str) -> list[Habitant]:
        if cible in ("tous", "Tous", "monde", "Monde", "*", ""):
            return list(self.habitants.values())
        return [h for h in self.habitants.values()
                if cible in (h.id, h.nom)]

    def _appliquer_injections(self, T: int, evts: list[dict]) -> None:
        for inj in self.injections:
            cible = inj["cible"]
            try:
                valeur = float(inj["valeur"]) if inj["valeur"] is not None else None
            except (TypeError, ValueError):
                valeur = None
            # Cibles historiques « puits »/« contact » : toute la population
            # révise la croyance correspondante, pondérée par sa confiance.
            if cible in ("puits", "contact", "contacts") and valeur is not None:
                belief = "puits" if cible == "puits" else "contacts"
                cible_front = "puits" if cible == "puits" else "contact"
                confiance = 0.9 if inj["source"] == "Dispensaire" else 0.35
                for h in self.habitants.values():
                    avant = h.croyances()[belief]
                    nouvelle = h.ajuster_croyance(
                        belief, 0.5 * confiance * (valeur - avant)
                    )
                    h.memoriser({
                        "tour": T,
                        "genre": "intervention",
                        "detail": f"{inj['source']} : {inj['contenu']}",
                        "importance": 3,
                    })
                    evts.append({
                        "tour": T,
                        "habitant": h.nom,
                        "agent_id": h.id,
                        "type": "souvenir",
                        "genre": "intervention",
                        "detail": h.memoire[-1]["detail"],
                        "sim_time": self._sim_time(),
                    })
                    evts.append({
                        "tour": T,
                        "habitant": h.nom,
                        "agent_id": h.id,
                        "type": "croyance",
                        "cible": cible_front,
                        "valeur": nouvelle,
                        "source": inj["source"],
                        "sim_time": self._sim_time(),
                    })
                cibles = list(self.habitants.values())
            else:
                cibles = self._cibles_injection(cible)
                if valeur is not None:
                    for h in cibles:
                        h.ajuster_croyance(h.croyance_dominante(), valeur)
            evts.append({
                "tour": T,
                "habitant": "Utilisateur",
                "agent_id": "utilisateur",
                "type": "injection",
                "injection_id": inj["id"],
                "cible": cible,
                "contenu": inj["contenu"],
                "valeur": inj["valeur"],
                "source": inj["source"],
                "cibles": [h.id for h in cibles],
                "sim_time": self._sim_time(),
            })
        self.injections.clear()

    def _config_politique(self) -> dict:
        if self.politique is None or self.politique == "aucune":
            return {"mesures": (), "seuil_fermeture": 99}
        if isinstance(self.politique, dict):
            return {
                "mesures": tuple(self.politique.get("mesures", ())),
                "seuil_fermeture": int(self.politique.get("seuil_fermeture", 99)),
            }
        from backend.config_adaptee import POLITIQUES
        return POLITIQUES.get(str(self.politique),
                              {"mesures": (), "seuil_fermeture": 99})

    def _appliquer_politique(self, T: int, evts: list[dict]) -> None:
        config = self._config_politique()
        mesures = config["mesures"]
        if not mesures:
            return
        comptes = self.compter()
        actifs = (comptes[EtatSante.INFECTIEUX_SYMPTOMATIQUE.value]
                  + comptes[EtatSante.INFECTIEUX_ASYMPTOMATIQUE.value])
        if actifs < config["seuil_fermeture"]:
            return
        nouveaux = [m for m in mesures if m not in self.lieux_fermes]
        if not nouveaux:
            return
        self.lieux_fermes.update(nouveaux)
        evts.append({
            "tour": T,
            "habitant": "Monde",
            "agent_id": "monde",
            "type": "policy.fermeture",
            "lieux": nouveaux,
            "seuil_fermeture": config["seuil_fermeture"],
            "actifs": actifs,
            "sim_time": self._sim_time(),
        })

    def bloc_llm(self) -> dict:
        """Bloc ``llm`` attendu par le bilan Godot (cumul sur le run)."""
        return {
            "appels": (self.stats["appels_s1"] + self.stats["appels_s2"]
                       + self.stats["appels_conversation"]),
            "appels_s1": self.stats["appels_s1"],
            "appels_s2": self.stats["appels_s2"],
            "appels_conversation": self.stats["appels_conversation"],
            "tokens_entree": (self.stats["tokens_entree"]
                              + self.stats["tokens_conversation_entree"]),
            "tokens_sortie": (self.stats["tokens_sortie"]
                              + self.stats["tokens_conversation_sortie"]),
            "ms": list(self.stats["latences_ms"]),
        }

    def bloc_temporel(self) -> dict:
        """Compteurs temporels historiques, approchés depuis le moteur adapté."""
        replis = (self.stats["replis_s2"] + self.stats["replis_laya"]
                  + self.stats["replis_conversation"])
        decisions = self.stats["decisions"]
        return {
            "violations": 0,
            "delais_depasses": replis,
            "soumis": decisions,
            "appliques": decisions,
            "ignores": self.stats["replis_s2"],
            "satures": 0,
            "abandonnees": 0,
            "reponses_tardives": replis,
            "tardives_tokens_entree": 0,
            "tardives_tokens_sortie": 0,
            "tardives_ms": 0,
            "arret_annulees": 0,
            "arret_en_cours": 0,
            "arret_terminees": 0,
        }

    def compter(self) -> dict[str, int]:
        return {e.value: sum(1 for h in self.habitants.values() if h.etat.etat == e) for e in EtatSante}

    def avancer(self) -> list[dict]:
        """Avance d'un tour de simulation. Retourne les événements produits."""
        self._avancer_horloge()
        T = self.tour
        evts = []

        # 0. Injections API (rumeurs/événements) programmées pour ce tour
        self._appliquer_injections(T, evts)

        # 1. Information officielle (bulletin dispensaire)
        self._information_officielle(T, evts)

        # 1bis. Politique publique (fermetures de lieux)
        self._appliquer_politique(T, evts)

        # 2. Décisions et déplacements
        risque = min(1.0, 2.0 * self._bulletin() / max(1, len(self.habitants)))
        self._decisions(T, evts, risque)

        # 3. Santé : transmission + progression états
        self._sante(T, evts)

        # 4. Indicateurs d'émergence
        self._calculer_indicateurs(T, evts)

        # 5. Persistance des croyances (mémoire collective) pour ce run.
        if self.store is not None:
            for h in self.habitants.values():
                self.store.upsert_beliefs(
                    run_id=self.run_id,
                    agent_id=h.id,
                    croyance_contacts=h.croyance_contact,
                    croyance_puits=h.croyance_puits,
                    croyance_invente=h.croyance_invente,
                    confiance_dispensaire=h.confiance,
                    updated_at_sim=self._sim_time(),
                )

        self.historique_infectes.append(self.compter()[EtatSante.INFECTIEUX_ASYMPTOMATIQUE] +
                                        self.compter()[EtatSante.INFECTIEUX_SYMPTOMATIQUE])
        self.evenements.extend(evts)
        return evts
