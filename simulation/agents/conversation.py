"""Conversations libres entre agents coprésents.

Un échange = une seule requête LLM qui produit la réplique du locuteur et la
réponse de l'auditeur. Les textes sont ensuite archivés dans l'événement
``agent.conversation`` ; le rejeu les relit sans nouvel appel LLM.
"""

from __future__ import annotations

SYSTEME_CONVERSATION = (
    "Tu joues deux habitants d'un village fictif confronté à une épidémie "
    "appelée « fièvre grise ». Écris un échange bref : une ou deux phrases "
    "pour le locuteur, une ou deux phrases pour la réponse. Reste naturel, "
    "en français, et ancré dans les croyances de chaque personnage. "
    "Ne sors jamais du rôle et ne mentionne pas être une IA. "
    "Réponds uniquement en JSON avec les champs 'texte' (locuteur) et "
    "'reponse' (auditeur)."
)

_PHRASES_CROYANCE = {
    "contacts": "la maladie se transmet surtout par les contacts entre habitants",
    "puits": "le puits est peut-être à l'origine de la maladie",
    "inventé": "une rumeur circule sur une cause inventée",
}


def phrase_croyance(croyances: dict[str, float]) -> str:
    """Traduit la croyance dominante d'un agent en une phrase courte."""
    dominante = max(croyances, key=croyances.get)
    return _PHRASES_CROYANCE.get(dominante, "personne ne sait vraiment ce qui se passe")


def construire_question(locuteur: dict, auditeur: dict, lieu: str) -> str:
    """Construit la situation présentée au modèle pour un échange."""
    return (
        f"Lieu : {lieu}. "
        f"{locuteur['nom']} ({locuteur['role']}) pense que "
        f"{phrase_croyance(locuteur['croyances'])}. "
        f"{auditeur['nom']} ({auditeur['role']}) pense que "
        f"{phrase_croyance(auditeur['croyances'])}. "
        "Fais-les échanger deux courtes répliques sur la fièvre grise."
    )


def generer_echange_local(locuteur: dict, auditeur: dict, lieu: str) -> dict:
    """Échange instantané sans LLM, ancré dans les croyances dominantes.

    Utilisé quand le mode local est demandé ou quand aucun client Ollama n'est
    disponible, afin de pouvoir rejouer des dialogues sans latence.
    """
    croyance_locuteur = phrase_croyance(locuteur["croyances"])
    croyance_auditeur = phrase_croyance(auditeur["croyances"])
    texte = f"Au {lieu}, on entend que {croyance_locuteur}. Et toi, qu'en penses-tu ?"
    if croyance_auditeur == croyance_locuteur:
        reponse = f"Je pense la même chose : {croyance_auditeur}."
    else:
        reponse = (f"Ici, plusieurs croient plutôt que {croyance_auditeur}. "
                   "Je préfère rester prudent.")
    return {"texte": texte, "reponse": reponse,
            "metadonnees": {"ms": 0, "tokens_entree": 0, "tokens_sortie": 0,
                            "local": True}}


def generer_echange(
    llm_client,
    *,
    locuteur: dict,
    auditeur: dict,
    lieu: str,
    modele: str,
    temperature: float = 0.7,
) -> dict | None:
    """Retourne ``{texte, reponse, metadonnees}`` ou ``None`` si le LLM échoue."""
    if llm_client is None:
        return None
    reponse = llm_client.generer(
        SYSTEME_CONVERSATION,
        construire_question(locuteur, auditeur, lieu),
        modele=modele,
        temperature=temperature,
    )
    if not reponse or not reponse.get("ok"):
        return None
    texte = reponse.get("texte")
    replique = reponse.get("reponse")
    if not texte or not replique:
        return None
    return {
        "texte": texte,
        "reponse": replique,
        "metadonnees": reponse.get("_metriques", {}),
    }
