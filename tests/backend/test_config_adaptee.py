"""Tests du pont de configuration front (API) -> moteur adapté."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.config_adaptee import (
    ConfigInvalide,
    MODELE_GRAND,
    MODELE_PETIT,
    construire_config,
)

ENV = {"LAYA_URL": "http://laya:8081/decider", "OLLAMA_HOST": "http://ollama:11434"}


def test_regles_desactive_llm_et_modeles():
    config = construire_config({"strategie": "regles", "nombre_agents": 7}, ENV)
    assert len(config["profils"]) == 7
    assert all(p["decision"] == "regles" for p in config["profils"])
    assert config["llm"]["actif"] is False
    assert config["laya_url"] == "http://laya:8081/decider"


def test_hybride_affecte_ilse_puis_affectation_explicite():
    config = construire_config(
        {
            "strategie": "hybride",
            "nombre_agents": 7,
            "affectations": {"corvale-002": MODELE_GRAND},
        },
        ENV,
    )
    par_id = {p["id"]: p for p in config["profils"]}
    assert par_id["corvale-003"]["decision"] == MODELE_PETIT  # Ilse
    assert par_id["corvale-002"]["decision"] == MODELE_GRAND
    assert par_id["corvale-002"]["model_tier"] == "grand"
    assert par_id["corvale-001"]["decision"] == "regles"
    assert config["llm"]["actif"] is True


def test_options_transmises_telles_quelles():
    config = construire_config(
        {
            "strategie": "regles",
            "archi": "unique",
            "mode": "asynchrone",
            "politique": "marche2",
            "rag": True,
            "graine": 7,
            "tours": 12,
        },
        ENV,
    )
    assert config["archi"] == "unique"
    assert config["mode"] == "asynchrone"
    assert config["politique"] == "marche2"
    assert config["rag"] is True
    assert config["graine"] == 7 and config["tours"] == 12
    assert config["llm"]["url"] == "http://ollama:11434"


def test_population_etendue_avec_ids_uniques():
    config = construire_config({"strategie": "regles", "nombre_agents": 10}, ENV)
    ids = [p["id"] for p in config["profils"]]
    assert len(ids) == len(set(ids)) == 10
    assert ids[0] == "corvale-001" and ids[-1] == "corvale-010"
    assert config["profils"][-1]["nom"] == "Habitant 10"


def test_valeurs_invalides_rejetees():
    for api in (
        {"strategie": "magique"},
        {"archi": "hybride"},
        {"mode": "rapide"},
        {"politique": "inconnue"},
        {"nombre_agents": 3},
        {"affectations": {"corvale-999": "regles"}},
    ):
        try:
            construire_config(api, ENV)
        except ConfigInvalide:
            continue
        raise AssertionError(f"config acceptée à tort : {api}")
