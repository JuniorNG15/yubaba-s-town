import decision_llm



def decider(m, h, documents, variante="v1", k=0):
    """Même décision que decision_llm.decider (prompt v1), avec les documents retrouvés ajoutés à la situation.
    `documents` est le texte produit par rag_agents.texte_documents (vide = comportement v1 inchangé)."""
    return decision_llm.decider(m, h, variante=variante, k=k, documents=documents)
