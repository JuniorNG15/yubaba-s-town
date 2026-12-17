"""Contrat versionné conservant les champs plats des événements historiques.

sim_time est désormais une chaîne au format « J3 · 14:00 » (voir simulation/core/horloge.py).
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from uuid import uuid4

from simulation.core.horloge import SimTime

CHAMPS = frozenset(('event_id', 'event_type', 'schema_version', 'run_id',
                    'agent_id', 'sim_time', 'processed_at', 'payload', 'sequence'))


def valider(e: dict) -> None:
    """Valide une enveloppe v1 ; lève ValueError si elle est invalide."""
    if not isinstance(e, dict) or not CHAMPS.issubset(e):
        raise ValueError('Enveloppe incomplète ou non objet')
    if type(e['schema_version']) is not int or e['schema_version'] != 1:
        raise ValueError('schema_version doit être 1')
    for champ in ('event_id', 'event_type', 'run_id', 'agent_id', 'processed_at'):
        if not isinstance(e[champ], str) or not e[champ].strip():
            raise ValueError(f'{champ} doit être une chaîne non vide')
    if type(e['sequence']) is not int or e['sequence'] < 0:
        raise ValueError('sequence doit être un entier positif ou nul')
    # sim_time : chaîne « J3 · 14:00 » (format courant) ou nombre historique
    temps = e['sim_time']
    if isinstance(temps, str):
        SimTime.parse(temps)
    elif type(temps) not in (int, float) or not math.isfinite(temps) or temps < 0:
        raise ValueError('sim_time doit être une chaîne « J3 · 14:00 » ou un nombre positif')
    try:
        date = datetime.fromisoformat(e['processed_at'].replace('Z', '+00:00'))
        if date.utcoffset() is None:
            raise ValueError('Fuseau horaire manquant')
    except (ValueError, OverflowError) as exc:
        raise ValueError('processed_at invalide') from exc
    payload = e['payload']
    if not isinstance(payload, dict) or CHAMPS.intersection(payload):
        raise ValueError('payload doit être un objet sans champs réservés')
    for champ, valeur in payload.items():
        if champ not in e or e[champ] != valeur:
            raise ValueError(f'Champ plat incohérent : {champ}')
    if 'type' in e and e['type'] != e['event_type']:
        raise ValueError('type et event_type incohérents')
    try:
        json.dumps(e, allow_nan=False)
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise ValueError('Événement non sérialisable en JSON strict') from exc


def envelopper(e: dict, run_id: str, sequence: int) -> dict:
    """Retourne une nouvelle enveloppe sans modifier l'événement source."""
    if not isinstance(e, dict):
        raise ValueError("L'événement doit être un objet")
    payload = {k: v for k, v in e.items() if k not in CHAMPS}
    sim_time = e.get('sim_time')
    if sim_time is None:
        # Génère un sim_time par défaut J0 · 00:00 si absent
        sim_time = str(SimTime(jour=0, heure=0, minute=0))
    resultat = {
        **payload,
        'event_id': str(uuid4()),
        'event_type': e.get('event_type', e.get('type')),
        'schema_version': 1,
        'run_id': run_id,
        'agent_id': e.get('agent_id') or e.get('habitant'),
        'sim_time': sim_time,
        'processed_at': datetime.now(timezone.utc).isoformat(),
        'payload': payload,
        'sequence': sequence,
    }
    valider(resultat)
    return resultat
