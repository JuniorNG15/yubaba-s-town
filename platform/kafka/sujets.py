"""Définition des sujets Kafka et schémas versionnés.

Chaque événement publié porte un event_type correspondant à un sujet.
Les schémas JSON sont versionnés dans docs/schemas/*.v1.json.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SujetKafka:
    nom: str
    description: str
    schema_version: str = "1.0"


# Sujets d'événements du monde simulé
SUJETS = {
    "contact.transmission": SujetKafka(
        nom="contact.transmission",
        description="Contact contaminant entre deux agents (agent × agent)",
        schema_version="1.0",
    ),
    "agent.health.changed": SujetKafka(
        nom="agent.health.changed",
        description="Transition d'état de santé (S→E→Ia/Is→D→R)",
        schema_version="1.0",
    ),
    "agent.utterance": SujetKafka(
        nom="agent.utterance",
        description="Message en langage naturel émis par un agent",
        schema_version="1.0",
    ),
    "agent.belief.changed": SujetKafka(
        nom="agent.belief.changed",
        description="Mise à jour des croyances d'un agent (contacts/puits/inventé)",
        schema_version="1.0",
    ),
    "agent.symptom.changed": SujetKafka(
        nom="agent.symptom.changed",
        description="Changement ou révélation de symptôme (phénotype)",
        schema_version="1.0",
    ),
    "dispensary.bulletin": SujetKafka(
        nom="dispensary.bulletin",
        description="Message officiel daté du dispensaire",
        schema_version="1.0",
    ),
    "world.injection": SujetKafka(
        nom="world.injection",
        description="Perturbation manuelle injectée via Godot",
        schema_version="1.0",
    ),
    "world.param_change": SujetKafka(
        nom="world.param_change",
        description="Modification de paramètre épidémique (beta, gamma, etc.)",
        schema_version="1.0",
    ),
}

# Sujets d'indicateurs (calculés par le consommateur d'indicateurs)
INDICATEURS = {
    "indicator.emergence": SujetKafka(
        nom="indicator.emergence",
        description="A(t), H(t), E(t) — contexte commun et indice d'émergence",
        schema_version="1.0",
    ),
    "indicator.confiance_dispensaire": SujetKafka(
        nom="indicator.confiance_dispensaire",
        description="Confiance envers le dispensaire, par ville et quartier",
        schema_version="1.0",
    ),
    "indicator.delta_t_info": SujetKafka(
        nom="indicator.delta_t_info",
        description="Décalage entre sim_time et prise en compte des indicateurs",
        schema_version="1.0",
    ),
}


def nom_sujet(event_type: str) -> str:
    """Retourne le sujet Kafka pour un event_type donné."""
    if event_type in SUJETS:
        return SUJETS[event_type].nom
    if event_type.startswith("indicator."):
        return INDICATEURS[event_type].nom
    # Sujet par défaut pour tout autre type
    return "evenements-monde-v1"
