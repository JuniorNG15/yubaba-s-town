"""Adaptateur des événements du moteur adapté vers le contrat lu par Godot.

Le moteur émet des événements riches (``agent.health.changed``,
``indicator.emergence``, ``policy.fermeture``...) alors que
``godot/core/presentation_state.gd`` attend les types historiques
(``contamination``, ``guerison``, ``croyance``, ``indicateurs``, ``mesure``...).

La traduction se fait à la frontière (pont Kafka -> TCP) pour ne pas modifier
le schéma interne du moteur ni ses tests.
"""

from __future__ import annotations

ETATS_FRONT = {
    "S": "S",
    "E": "S",
    "Ia": "I",
    "Is": "I",
    "D": "I",
    "R": "R",
}

CROYANCES_FRONT = {
    "contacts": "contact",
    "contact": "contact",
    "puits": "puits",
    "inventé": "invention",
    "invente": "invention",
}


def _base(e: dict, type_evt: str, **extra) -> dict:
    resultat = {
        "tour": e.get("tour", 0),
        "habitant": e.get("habitant", ""),
        "agent_id": e.get("agent_id") or e.get("habitant", ""),
        "type": type_evt,
        "sim_time": e.get("sim_time", ""),
    }
    resultat.update(extra)
    return resultat


def adapter(e: dict) -> list[dict]:
    """Traduit un événement (brut ou enveloppe) en 0..n événements Godot."""
    if not isinstance(e, dict):
        return []
    type_evt = e.get("event_type") or e.get("type")
    if not type_evt:
        return []

    if type_evt == "init":
        return [dict(e, type="init",
                     etat=ETATS_FRONT.get(str(e.get("etat", "S")), "S"))]

    if type_evt in ("deplacement", "decision", "contamination", "guerison",
                    "croyance", "confiance", "souvenir", "conversation",
                    "injection", "tour_fin", "mesure", "indicateurs",
                    "appel_llm", "erreur_technique", "rag",
                    "run_demarre", "run_fin"):
        return [dict(e, type=type_evt)]

    if type_evt == "agent.health.changed":
        precedent = str(e.get("previous_state", "S"))
        nouveau = str(e.get("new_state", "S"))
        if nouveau == "R":
            return [_base(e, "guerison")]
        if nouveau in ("Ia", "Is", "D") and precedent not in ("Ia", "Is", "D"):
            return [_base(e, "contamination", etat="I")]
        return []

    if type_evt == "contact.transmission":
        return [_base(e, "contamination", etat="I",
                      source=e.get("source", ""))]

    if type_evt == "agent.belief.changed":
        cible = CROYANCES_FRONT.get(str(e.get("cible", "")))
        if cible is None:
            return []
        return [_base(e, "croyance", cible=cible,
                      valeur=e.get("valeur", 0.0),
                      source=e.get("source", ""))]

    if type_evt == "agent.symptom.changed":
        return [_base(e, "souvenir",
                      detail=f"symptôme : {e.get('symptome', 'inconnu')}")]

    if type_evt == "agent.conversation":
        # Le front historique attend « habitant » = auditeur (celui qui répond)
        # et « avec » = locuteur (celui qui initie l'échange).
        locuteur = str(e.get("habitant", ""))
        auditeur = str(e.get("avec", ""))
        return [_base(e, "conversation",
                      habitant=auditeur,
                      agent_id=e.get("avec_id") or auditeur,
                      avec=locuteur,
                      avec_id=e.get("agent_id") or locuteur,
                      interlocuteur_id=e.get("agent_id") or locuteur,
                      texte=e.get("texte", ""),
                      reponse=e.get("reponse", ""),
                      accepte=True,
                      lieu=e.get("lieu", ""))]

    if type_evt == "indicator.emergence":
        parts = {
            "contacts": max(0.0, float(e.get("A_contacts", 0.0) or 0.0)),
            "puits": max(0.0, float(e.get("A_puits", 0.0) or 0.0)),
            "invente": max(0.0, float(e.get("A_invente", 0.0) or 0.0)),
        }
        total = sum(parts.values())
        if total > 0:
            parts = {cle: valeur / total for cle, valeur in parts.items()}
            accord = max(parts.values())
            exactitude = parts["contacts"]
        else:
            accord = exactitude = 0.0
        infectieux = int(e.get("I", 0) or 0)
        retablis = int(e.get("R", 0) or 0)
        extra = {}
        if isinstance(e.get("llm"), dict):
            extra["llm"] = e["llm"]
        if isinstance(e.get("temporel"), dict):
            extra["temporel"] = e["temporel"]
        return [_base(e, "indicateurs",
                      S=int(e.get("S", 0) or 0),
                      I=infectieux,
                      R=retablis,
                      accord=round(accord, 4),
                      exactitude=round(exactitude, 4),
                      contexte_commun=round(accord * exactitude, 4),
                      rumeur=float(e.get("rumeur", parts.get("puits", 0.0)) or 0.0),
                      confiance=float(e.get("confiance", 0.0) or 0.0),
                      comportement=float(e.get("comportement", 0.0) or 0.0),
                      contagion=infectieux,
                      cumul=infectieux + retablis,
                      A_contacts=e.get("A_contacts", 0.0),
                      A_puits=e.get("A_puits", 0.0),
                      A_invente=e.get("A_invente", 0.0),
                      H=e.get("H", 0.0),
                      E=e.get("E", 0.0),
                      **extra)]

    if type_evt == "policy.fermeture":
        return [
            _base(e, "mesure", lieu=lieu, action="fermeture",
                  motif="seuil épidémique atteint")
            for lieu in e.get("lieux", [])
        ]

    return []


def adapter_liste(evenements) -> list[dict]:
    resultat: list[dict] = []
    for e in evenements:
        resultat.extend(adapter(e))
    return resultat
