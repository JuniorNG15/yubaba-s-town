"""Traduction de la configuration de l'API Godot vers le moteur adapté.

L'API locale (``backend/serveur.py``) reçoit le contrat historique du tableau de
bord : ``nombre_agents``, ``mode``, ``strategie``, ``archi``, ``rag``, ``graine``,
``tours``, ``beta``, ``gamma``, ``delai_bulletin``, ``politique`` et, au besoin,
``affectations``. Le moteur adapté (``simulation.core.main`` + ``backend/monde.py``)
attend une configuration en profils explicites (``config/mondes_vivants.json``).

Ce module fait la correspondance une seule fois, de façon testable :

- ``affectations`` par habitant -> ``decision`` et ``model_tier`` du profil ;
- ``strategie`` ``regles`` -> tous les agents en règles ;
- ``strategie`` ``hybride`` -> les agents listés (défaut : Ilse) puis les
  affectations explicites utilisent un modèle ;
- ``archi`` ``unique`` / ``routeur`` -> transmis au moteur ;
- ``mode`` ``synchrone`` / ``asynchrone`` -> transmis au moteur ;
- ``politique`` -> transmis au moteur ;
- ``rag`` -> active ou non la récupération vectorielle.
"""

from __future__ import annotations

import os
from typing import Any

try:  # exécution en paquet (python -m) ou en script (python backend/...)
    from .affectations import id_habitant, valider_affectations
except ImportError:  # pragma: no cover - chemin script historique
    from affectations import id_habitant, valider_affectations


MODELE_PETIT = "qwen2.5:1.5b-instruct"
MODELE_GRAND = "qwen2.5:3b-instruct"
MODELES = (MODELE_PETIT, MODELE_GRAND)

POLITIQUES = {
    "aucune": {"mesures": (), "seuil_fermeture": 99},
    "ecole2": {"mesures": ("École",), "seuil_fermeture": 2},
    "marche3": {"mesures": ("Marché",), "seuil_fermeture": 3},
    "marche2": {"mesures": ("Marché",), "seuil_fermeture": 2},
    "marche1": {"mesures": ("Marché",), "seuil_fermeture": 1},
    "ecole_marche2": {"mesures": ("École", "Marché"), "seuil_fermeture": 2},
}

# Profils de base : mêmes noms et mêmes rôles que le village affiché par Godot.
PROFILS_BASE = [
    dict(nom="Mara", role="soignante", quartier="haut", confiance=0.90,
         croyance_puits=0.20, croyance_contact=0.80, croyance_invente=0.0,
         seuil=1.0, habituels=["Dispensaire", "Marché"], budget_appels_s2=5,
         position=(0.0, 60.0), zone="peripherie"),
    dict(nom="Tomas", role="commerçant", quartier="bas", confiance=0.50,
         croyance_puits=0.50, croyance_contact=0.30, croyance_invente=0.2,
         seuil=0.8, habituels=["Marché", "Puits"], budget_appels_s2=5,
         position=(-40.0, 0.0), zone="centre"),
    dict(nom="Ilse", role="parent", quartier="bas", confiance=0.60,
         croyance_puits=0.70, croyance_contact=0.50, croyance_invente=0.3,
         seuil=0.3, habituels=["École", "Marché", "Puits"], budget_appels_s2=3,
         position=(0.0, 0.0), zone="centre"),
    dict(nom="Bram", role="sceptique", quartier="bas", confiance=0.20,
         croyance_puits=0.30, croyance_contact=0.10, croyance_invente=0.4,
         seuil=0.9, habituels=["Atelier", "Marché", "Puits"], budget_appels_s2=2,
         position=(40.0, 0.0), zone="centre"),
    dict(nom="Noa", role="personne âgée", quartier="haut", confiance=0.80,
         croyance_puits=0.40, croyance_contact=0.60, croyance_invente=0.1,
         seuil=0.2, habituels=["Marché", "Dispensaire", "Puits"], budget_appels_s2=3,
         position=(0.0, -60.0), zone="peripherie"),
    dict(nom="Oren", role="ouvrier", quartier="bas", confiance=0.45,
         croyance_puits=0.55, croyance_contact=0.30, croyance_invente=0.2,
         seuil=0.8, habituels=["Atelier", "Marché"], budget_appels_s2=2,
         position=(20.0, -20.0), zone="centre"),
    dict(nom="Silan", role="ouvrier", quartier="bas", confiance=0.45,
         croyance_puits=0.55, croyance_contact=0.30, croyance_invente=0.2,
         seuil=0.8, habituels=["Atelier", "Marché"], budget_appels_s2=2,
         position=(25.0, -25.0), zone="centre"),
]

AGENTS_LLM_DEFAUT = ("Ilse",)


class ConfigInvalide(ValueError):
    """Configuration d'API non traduisible vers le moteur adapté."""


def _tier(decision: str) -> str:
    return "grand" if decision == MODELE_GRAND else "petit"


def _decision(nom: str, strategie: str, affectations: dict[str, str],
              agents_llm: tuple[str, ...], identifiant: str) -> str:
    if strategie == "regles":
        return "regles"
    if identifiant in affectations:
        return affectations[identifiant]
    if nom in agents_llm:
        return MODELE_PETIT
    return "regles"


def _profils(nombre_agents: int, strategie: str, affectations: dict[str, str],
             agents_llm: tuple[str, ...]) -> list[dict[str, Any]]:
    profils: list[dict[str, Any]] = []
    for i in range(1, nombre_agents + 1):
        base = dict(PROFILS_BASE[(i - 1) % len(PROFILS_BASE)])
        if i > len(PROFILS_BASE):
            base["nom"] = f"Habitant {i}"
        identifiant = id_habitant(i)
        decision = _decision(base["nom"], strategie, affectations, agents_llm, identifiant)
        base.update(
            id=identifiant,
            model_tier=_tier(decision),
            decision=decision,
        )
        profils.append(base)
    return profils


def construire_config(api: dict, environ: dict[str, str] | None = None) -> dict:
    """Retourne une configuration complète pour ``simulation.core.main``.

    Lève :class:`ConfigInvalide` si une valeur est hors contrat ; l'API la
    convertit en réponse 400.
    """
    if not isinstance(api, dict):
        raise ConfigInvalide("La configuration doit être un objet JSON")
    environ = os.environ if environ is None else environ

    strategie = api.get("strategie", "regles")
    if strategie not in ("regles", "hybride"):
        raise ConfigInvalide("strategie doit être regles ou hybride")
    archi = api.get("archi", "routeur")
    if archi not in ("unique", "routeur"):
        raise ConfigInvalide("archi doit être unique ou routeur")
    mode = api.get("mode", "synchrone")
    if mode not in ("synchrone", "asynchrone"):
        raise ConfigInvalide("mode doit être synchrone ou asynchrone")

    nombre_agents = api.get("nombre_agents", 7)
    if type(nombre_agents) is not int or not 7 <= nombre_agents <= 200:
        raise ConfigInvalide("nombre_agents doit être compris entre 7 et 200")

    affectations = api.get("affectations") or {}
    if not isinstance(affectations, dict):
        raise ConfigInvalide("affectations doit être un objet")
    try:
        valider_affectations(affectations, {id_habitant(i) for i in range(1, nombre_agents + 1)})
    except ValueError as exc:
        raise ConfigInvalide(str(exc)) from exc

    agents_llm = tuple(api.get("agents_llm", AGENTS_LLM_DEFAUT))
    profils = _profils(nombre_agents, strategie, affectations, agents_llm)
    llm_actif = any(p["decision"] != "regles" for p in profils)

    politique = api.get("politique", "marche2")
    if politique not in POLITIQUES:
        raise ConfigInvalide("politique inconnue : " + str(politique))

    return {
        "graine": api.get("graine", 42),
        "tours": api.get("tours", 40),
        "pause": float(api.get("pause", 0.15)),
        "beta": api.get("beta", 0.25),
        "gamma": api.get("gamma", 0.1),
        "delai_bulletin": api.get("delai_bulletin", 2),
        "infectes_initiaux": ["Oren", "Silan"],
        "mode": mode,
        "archi": archi,
        "strategie": strategie,
        "rag": bool(api.get("rag", False)),
        "politique": politique,
        "laya_url": (api.get("laya_url")
                     or environ.get("LAYA_URL", "http://localhost:8081/decider")),
        "llm": {
            "url": environ.get("OLLAMA_HOST", "http://localhost:11434"),
            "modele_defaut": MODELE_PETIT,
            "actif": llm_actif,
        },
        "conversations": {
            "actif": bool(api.get("conversations", False)),
            "modele": MODELE_PETIT,
            "temperature": 0.7,
            "max_par_tour": int(api.get("conversations_max", 2)),
            "mode": (api.get("conversations_mode") or "llm"),
        },
        "profils": profils,
    }
