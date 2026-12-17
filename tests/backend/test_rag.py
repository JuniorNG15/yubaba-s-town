"""Tests légers du RAG : embedding (fallback sans Ollama) et formateur de prompt."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.llm import embedding, EMBEDDING_DIM
from simulation.agents.rag_vectoriel import VectorRAG


class _FauxStore:
    """Store minimal pour tester VectorRAG.formater_pour_prompt sans base."""


def test_embedding_retourne_zeros_si_ollama_indisponible():
    """Ollama hors service : embedding renvoie un vecteur de zéros, ne bloque pas."""
    vecteur = embedding("quelque texte", timeout=1, url="http://localhost:19999")
    assert isinstance(vecteur, list)
    assert len(vecteur) == EMBEDDING_DIM
    assert all(x == 0.0 for x in vecteur)


def test_formater_pour_prompt():
    """formater_pour_prompt met en forme les documents récupérés."""
    rag = VectorRAG(_FauxStore())
    vide = rag.formater_pour_prompt([])
    assert vide == "Aucun document pertinent trouvé."

    docs = [
        {"titre": "Le puits", "contenu": "Le puits est peut-être à l'origine de la maladie.",
         "similarity": 0.87},
        {"titre": "Contacts", "contenu": "La maladie se transmet par les contacts.",
         "similarity": 0.62},
    ]
    forme = rag.formater_pour_prompt(docs)
    assert "Le puits" in forme
    assert "Contacts" in forme
    assert "0.87" in forme
    assert "0.62" in forme


if __name__ == "__main__":
    test_embedding_retourne_zeros_si_ollama_indisponible()
    test_formater_pour_prompt()
    print("✅ Tests RAG passent")
