"""Recherche cosinus dans pgvector sur le même corpus daté que BM25."""

import hashlib
import json
import math
import os
from urllib.request import Request, urlopen

import llm
from rag_agents import QUESTIONS

MODELE_EMBEDDING = "nomic-embed-text:v1.5"


def embeddings(textes):
    corps = {"model": MODELE_EMBEDDING, "input": textes, "keep_alive": 0}
    try:
        with urlopen(Request(llm.URL + "/api/embed", data=json.dumps(corps).encode(),
                             headers={"Content-Type": "application/json"}), timeout=45) as reponse:
            vecteurs = json.load(reponse)["embeddings"]
        if (len(vecteurs) != len(textes)
                or any(len(v) != 768 or not all(math.isfinite(x) for x in v) or not any(v) for v in vecteurs)):
            raise ValueError("vecteurs invalides")
        return vecteurs
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise RuntimeError("Embeddings Ollama indisponibles ou invalides") from exc


class CorpusVectoriel:
    def __init__(self, base):
        import psycopg2

        dsn = os.getenv("YUBABA_RAG_DATABASE_URL") or os.getenv("DATABASE_URL")
        if not dsn:
            raise RuntimeError("YUBABA_RAG_DATABASE_URL absent")
        self.documents = {d["id"]: d for d in base.docs}
        self.corpus = hashlib.sha256(json.dumps(
            [MODELE_EMBEDDING, base.docs], sort_keys=True).encode()).hexdigest()
        self.psy = psycopg2
        try:
            self.connexion = psycopg2.connect(dsn, connect_timeout=4, options="-c statement_timeout=5000")
        except (psycopg2.Error, UnicodeError) as exc:
            raise RuntimeError("Connexion PostgreSQL du RAG indisponible") from exc
        try:
            self._initialiser(base.docs)
        except psycopg2.Error as exc:
            self.close()
            raise RuntimeError("Index pgvector indisponible") from exc
        except BaseException:
            self.close()
            raise

    def _initialiser(self, documents):
        with self.connexion, self.connexion.cursor() as sql:
            sql.execute("CREATE EXTENSION IF NOT EXISTS vector")
            sql.execute("""CREATE TABLE IF NOT EXISTS yubaba_rag_documents (
                corpus TEXT NOT NULL, doc_id TEXT NOT NULL, jour INTEGER NOT NULL,
                embedding vector(768) NOT NULL, PRIMARY KEY (corpus, doc_id))""")
            sql.execute("SELECT doc_id FROM yubaba_rag_documents WHERE corpus=%s", (self.corpus,))
            index = {row[0] for row in sql.fetchall()}
        absents = [d for d in documents if d["id"] not in index]
        questions = [texte for texte, _ in QUESTIONS.values()]
        textes = ["search_query: " + q for q in questions]
        textes += [f"search_document: {d['titre']} {d['source']} {d['contenu']}" for d in absents]
        vecteurs = embeddings(textes)
        self.questions = dict(zip(questions, map(json.dumps, vecteurs[:len(questions)])))
        if absents:
            with self.connexion, self.connexion.cursor() as sql:
                sql.executemany("""INSERT INTO yubaba_rag_documents
                    (corpus, doc_id, jour, embedding) VALUES (%s, %s, %s, %s::vector)
                    ON CONFLICT DO NOTHING""",
                    [(self.corpus, d["id"], d["jour"], json.dumps(v))
                     for d, v in zip(absents, vecteurs[len(questions):])])

    def rechercher(self, question, jour, k):
        try:
            with self.connexion, self.connexion.cursor() as sql:
                sql.execute("""SELECT doc_id, 1 - (embedding <=> %s::vector) AS similarite
                    FROM yubaba_rag_documents WHERE corpus=%s AND jour <= %s
                    ORDER BY similarite DESC, jour, doc_id LIMIT %s""",
                    (self.questions[question], self.corpus, jour, k))
                return [(self.documents[doc_id], score) for doc_id, score in sql.fetchall()]
        except self.psy.Error as exc:
            raise RuntimeError("Recherche pgvector indisponible") from exc

    def close(self):
        self.connexion.close()
