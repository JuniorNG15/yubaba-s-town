"""Contrat de configuration des décisions par habitant."""

CHOIX_DECISION = ("regles", "qwen2.5:1.5b-instruct", "qwen2.5:3b-instruct")


def id_habitant(numero):
    return f"corvale-{numero:03d}"


def valider_affectations(affectations, ids=None):
    if not isinstance(affectations, dict):
        raise ValueError("affectations doit être un objet par identifiant d'habitant")
    for identifiant, choix in affectations.items():
        if not isinstance(identifiant, str) or (ids is not None and identifiant not in ids):
            raise ValueError(f"Identifiant d'habitant inconnu : {identifiant!r}")
        if choix not in CHOIX_DECISION:
            raise ValueError(f"Stratégie ou modèle inconnu pour {identifiant} : {choix!r}")
