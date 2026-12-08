"""RAG vectoriel : récupération sémantique depuis pgvector.

Remplace le RAG lexical BM25 par une recherche vectorielle sur pgvector.
"""

from __future__ import annotations

from typing import Any


class VectorRAG:
    """Récupération de documents pertinents par similarité cosinus (pgvector)."""

    def __init__(self, store):
        self.store = store

    def recuperer(
        self,
        query_embedding: list[float],
        agent_id: str | None = None,
        k: int = 4,
        source_filter: str | None = None,
    ) -> list[dict]:
        """Retourne les k chunks les plus proches de la requête."""
        return self.store.retrieve_kb(
            query_embedding=query_embedding,
            k=k,
            source_filter=source_filter,
        )

    def formater_pour_prompt(self, documents: list[dict]) -> str:
        """Formate les documents récupérés pour inclusion dans un prompt LLM."""
        if not documents:
            return "Aucun document pertinent trouvé."
        lignes = []
        for d in documents:
            titre = d.get("titre") or d.get("source") or "document"
            contenu = d.get("contenu", "")[:200]
            sim = d.get("similarity", 0)
            lignes.append(f"- [{titre}] (pertinence: {sim:.2f}) {contenu}")
        return "\n".join(lignes)


class MemoireCollective:
    """Calcule la mémoire collective (A(t), H(t), E(t)) à la volée depuis agent_beliefs."""

    def __init__(self, store):
        self.store = store
        import math
        self._math = math

    def calculer(self, run_id: str, nb_recits: int = 3) -> dict[str, float]:
        """Retourne A(t), H(t), E(t) et confiance moyenne depuis la DB pour un run."""
        agg = self.store.get_collective_beliefs(run_id)
        if not agg or agg.get("nb_agents", 0) == 0:
            return {
                "A_contacts": 0.33,
                "A_puits": 0.33,
                "A_invente": 0.33,
                "H": 0.0,
                "E": 0.0,
                "confiance_moyenne": 0.5,
            }

        total = agg["nb_agents"]
        p_contacts = agg["b_contacts"] / total
        p_puits = agg["b_puits"] / total
        p_invente = agg["b_invente"] / total

        # Entropie H(t)
        H = 0.0
        for p in (p_contacts, p_puits, p_invente):
            if p > 0:
                H -= p * self._math.log(p)

        # Indice d'émergence E(t) = 1 - H / log(K), K = 3
        K = nb_recits
        E = 1.0 - H / self._math.log(K) if K > 1 else 0.0

        return {
            "A_contacts": p_contacts,
            "A_puits": p_puits,
            "A_invente": p_invente,
            "H": H,
            "E": E,
            "confiance_moyenne": agg["confiance_moyenne_dispensaire"] or 0.5,
        }
